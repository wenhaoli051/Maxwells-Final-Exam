"""Private predeclared development cases and raw count/functional contract."""
from pathlib import Path
import json,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent/'public'))
import sheet_forward as optics
import independent
PRIVATE=Path(__file__).resolve().parent/'private_cases.json'
THRESHOLD=.03
DENOMINATOR_FLOOR=1e-12

def cases():
    rows=json.loads(PRIVATE.read_text(encoding='utf-8'))['cases']
    if len(rows)!=8:raise RuntimeError('Expected predeclared8development cases')
    return rows

def measured_case(row):
    # Trusted generator uses public FFT; submitted code never executes here.
    scout,frames=optics.measured_means(row['parameters'])
    if scout.shape!=(3,) or frames.shape!=(6,101) or not np.isfinite(frames).all() or (frames<0).any():
        raise RuntimeError('Trusted count generator shape/physical fault')
    rng=np.random.default_rng(row['poisson_seed'])
    return {'stage':'reconstruct','case_label':row['case_label'],'scout_counts':rng.poisson(scout).tolist(),
        'active_counts':rng.poisson(frames).tolist(),'detector_frequency_pixels':optics.detector_pixels().tolist(),
        'calibration':{'N':24,'pitch_um':.38,'lambda0_um':.532,'background_n':1.33,'output_plane_um':12.6,'NA':.25,
          'scout_modes':[[0,0],[1,0],[0,1]],'scout_photons_each':250000,
          'active_modes':[[4,1],[1,3],[-1,2]],'phase_steps_rad':[0.,float(np.pi/2)],'active_photons_each':1500000,
          'total_incident_photons':9750000},
        'held_requests':[{'first_mode':list(a),'second_mode':list(b) if b is not None else None,
             'phase_rad':float(phase),'wavelength_um':wave} for a,b,phase,wave in optics.HELD_REQUESTS]}

def checked_parameters(reply):
    if not isinstance(reply,dict) or 'parameters' not in reply:raise ValueError('Return parameters[100]')
    values=reply['parameters']
    if not isinstance(values,list) or len(values)!=100 or any(type(v) not in (int,float) for v in values):
        raise ValueError('Expected100real coefficients,not booleans')
    try:array=np.asarray(values,dtype=float)
    except (ValueError,OverflowError):raise ValueError('Parameter number out of range') from None
    if not np.isfinite(array).all():raise ValueError('Nonfinite parameters')
    optics.decode(array)
    return array

def score(actual,estimated):
    truth=independent.held(actual);predicted=independent.held(estimated)
    errors=[]
    for t,p in zip(truth,predicted):
        if t.shape!=p.shape or not np.isfinite(p).all():raise RuntimeError('Trusted held calculation fault')
        errors.append(float(np.linalg.norm(p-t)/max(float(np.linalg.norm(t)),DENOMINATOR_FLOOR)))
    return {'passed':all(v<=THRESHOLD for v in errors),'held_darkfield_relative_L2':errors,
        'maximum_held_error':max(errors),'threshold':THRESHOLD,'threshold_status':'provisional_development_target_noisyinverse_unqualified',
        'absolute_probability_no_normalization':True,'parameter_truth_not_scored':True}
