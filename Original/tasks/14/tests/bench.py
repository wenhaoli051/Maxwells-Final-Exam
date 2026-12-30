"""Trusted generated8-specimen panel;no import-time physicaldata generation."""
from pathlib import Path
import json,math,sys
sys.path.insert(0,str(Path(__file__).resolve().parent/"public"))
import numpy as np
from forward_private import instrument
from collection_tools import spectral_settings,reference_eta
from optics_math import stokes,depolarization_index

LOWER=np.array([375.,-92.,-28.,-.045,-.078,-.078])
UPPER=np.array([675.,92.,28.,.045,.078,.078])
LOCAL_LOWER=np.array([-52.,-.19,-.19]);LOCAL_UPPER=np.array([52.,.19,.19])
ENGINE,BUDGET=instrument()

def vector(value, size):
    if not isinstance(value,list) or len(value)!=size or any(type(x) not in (int,float) for x in value):
        raise ValueError(f'Expected a list of {size} finite numbers')
    try:
        output = np.asarray(value,dtype=float)
    except OverflowError:
        raise ValueError('Number is out of range') from None
    if not np.isfinite(output).all():
        raise ValueError('Reply contains a nonfinite number')
    return output


def checked_exposure(reply):
    if not isinstance(reply,dict) or set(reply)!={'exposures','budget_share_first'}:
        raise ValueError('Expected exposures and budget_share_first')
    share, = vector([reply['budget_share_first']],1)
    exposures = reply['exposures']
    if not isinstance(exposures,list) or len(exposures)!=2 or not .26<=share<=.74:
        raise ValueError('Expected two acquisitions with an admissible budget split')
    checked = []
    for exposure in exposures:
        w,a,z,c,h = vector(exposure,5)
        if not (490<=w<=674 and 46<=a<=76 and 0<=z<=180 and abs(c)<=.86
                and .024<=h<=.23 and abs(c)+h<=1):
            raise ValueError('Acquisition lies outside the public physical limits')
        checked.append([w,a,z,c,h])
    return checked,float(share)


def checked_mixed_exposure(reply, case):
    exposures, share = checked_exposure(reply)
    anchor = case['fixture_center']
    if type(anchor) not in (int, float) or not math.isfinite(anchor):
        raise ValueError('The calibrated fixture center must be a finite real number')
    for _, _, _, center, width in exposures:
        # Machine roundoff only: construction c = anchor +/- .040 can round
        # abs(c-anchor) above .040. These margins are at most four operand ULPs;
        # they are not optical, geometric, or measurement-error tolerances.
        width_roundoff = 4.0 * max(math.ulp(width), math.ulp(.100), math.ulp(.145))
        center_roundoff = 4.0 * max(math.ulp(center), math.ulp(anchor), math.ulp(.040))
        if (not .100-width_roundoff <= width <= .145+width_roundoff
                or abs(center-anchor) > .040+center_roundoff):
            raise ValueError('The relay accepts broad slits only, within 0.040 of the fixture center')
    return exposures, share


def validation_settings(stripe):
    c,h = stripe
    return [[462,74,99,c-.49*h,h*.34],[759,68,5,c+.45*h,h*.37],[469,49,74,c+.49*h,h*.33],
            [765,75,126,c-.47*h,h*.33],[535,57,25,c-.58*h,h*1.57],[612,73,109,c+.45*h,h*1.38],
            [656,70,13,-c,.12],[711,53,72,0,.37],
            [754,66,104,c,h*.65],[754,66,104,c,.24],[556,58,30,c,h*.65],[556,58,30,c,.22]]



def closed(value, low, high):
    margin=4*max(math.ulp(float(value)),math.ulp(float(low)),math.ulp(float(high)))
    return low-margin<=value<=high+margin


def checked_plan(reply,case):
    if not isinstance(reply,dict) or not all(k in reply for k in ('exposures','budget_share_first','polarizations')):
        raise ValueError('Expected exposures,budget_share_first,polarizations')
    exposures,share=checked_mixed_exposure({k:reply[k] for k in ('exposures','budget_share_first')},case)
    groups=reply['polarizations']
    if not isinstance(groups,list) or len(groups)!=2:raise ValueError('Exactlytwo polarizationgroups required')
    out=[]
    for group in groups:
        if not isinstance(group,dict) or 'input'not in group or 'analyzer'not in group:raise ValueError('input/analyzer Jonesangles required')
        u=vector(group['input'],2);v=vector(group['analyzer'],2);stokes(u);stokes(v)
        out.append({'input':u.tolist(),'analyzer':v.tolist()})
    return exposures,share,out


def checked_parameters(reply):
    if not isinstance(reply,dict) or not all(k in reply for k in ('parameters','stripe')):
        raise ValueError('Expected parameters[13] andstripe[2]')
    p=vector(reply['parameters'],13);s=vector(reply['stripe'],2)
    low=np.r_[LOWER,-np.pi/2,LOCAL_LOWER,LOCAL_LOWER]
    high=np.r_[UPPER,np.pi/2,LOCAL_UPPER,LOCAL_UPPER]
    if not all(closed(v,a,b) for v,a,b in zip(p,low,high)):raise ValueError('Film outside publicprocessbox')
    if not closed(s[0],-.73,.73) or not closed(s[1],.052,.12):raise ValueError('Stripe outside publicgeometrybox')
    return p,s,None


def load_fixture():
    document=json.loads((Path(__file__).parent/'fixtures/private_cases.json').read_bytes())
    if document.get('status')!='generation_complete' or len(document.get('cases',[]))!=8:
        raise RuntimeError('Fixed8case fixture generation pending;do not run native/paid')
    records=document['cases']
    for i,row in enumerate(records,1):
        if row['case_index']!=i:raise RuntimeError('Fixedcaseorder changed')
        checked_parameters({'parameters':row['parameters'],'stripe':row['stripe']})
    return records


RECORDS=load_fixture()
PRIVATE_PANEL=tuple((r['parameters'],r['stripe'],r['case_index'],r['seed'],r['fixture_center'],r['relay']) for r in RECORDS)


def initial_case(parameters,stripe,case_index,seed):
    record=RECORDS[case_index-1]
    if record['seed']!=seed or record['parameters']!=list(parameters) or record['stripe']!=list(stripe):
        raise RuntimeError('Casebinding mismatch')
    return {'initial':record['initial'],'locator':record['locator']}


def instrument_protocol(case,fixture,relay):
    return {**case,'fixture_center':float(fixture),'relay':list(relay)}


def with_shot(case,parameters,stripe,case_index,plan,seed):
    exposures,share,groups=plan;rng=np.random.default_rng(seed);shots=[]
    for i,(exposure,fraction,polarization) in enumerate(zip(exposures,(share,1-share),groups)):
        settings=spectral_settings(exposure,case['relay']);phases=np.full(7,i*np.pi/2)
        intensity=ENGINE.active(parameters,settings,stripe,phases,[polarization],ndepth=32,independent=True,purpose='graded_selected_shot')
        sigma=.00035*np.sqrt(.018/(fraction*exposure[-1]))
        if not np.isfinite(intensity).all():raise RuntimeError('Trusted activeinstrument nonfinite')
        shots.append({'exposure':exposure,'fraction':fraction,'polarization':polarization,
            'source_phase_rad':phases.tolist(),'reference_eta':reference_eta(phases).tolist(),
            'intensity':(intensity+rng.normal(0,sigma,7)).tolist(),'intensity_sigma':float(sigma)})
    return {**case,'shots':shots}


THRESHOLDS={'mueller_rms':.012,'mueller_max':.050,'aperture_delta_max':.016,'reflectance_max':.0026}


def physical_score(actual,geometry,case_index,estimate,estimated_geometry,unused):
    row=RECORDS[case_index-1];settings=row['held_settings']
    target=np.asarray(row['held_Mueller']);true_r=np.asarray(row['held_total_R'])
    prediction,estimated_r=ENGINE.incoherent(estimate,settings,estimated_geometry,ndepth=32,independent=True,purpose='graded_independent_prediction')
    delta=prediction-target
    td=depolarization_index(target[-4:].reshape(2,2,4,4));pd=depolarization_index(prediction[-4:].reshape(2,2,4,4))
    scores={'mueller_rms':float(np.sqrt(np.mean(delta**2))),'mueller_max':float(np.max(abs(delta))),
      'aperture_delta_max':float(np.max(abs(np.diff(td)-np.diff(pd)))),
      'reflectance_max':float(np.max(abs(true_r-estimated_r)))}
    if not all(math.isfinite(v) for v in scores.values()):raise RuntimeError('Trusted derivedscore nonfinite')
    return {**scores,'criteria':{k:v<=THRESHOLDS[k] for k,v in scores.items()},
       'passed':all(v<=THRESHOLDS[k] for k,v in scores.items()),
       'parameter_truth_differences_are_diagnostic_only':True}
