class SubmittedAnswerError(ValueError):
    """Explicit invalid submitted fields, shapes or declared bounds."""


import numpy as np
import physics

def require_array(value,shape):
    try:
        x=np.array(value)
    except (ValueError,TypeError,OverflowError) as exc:
        raise SubmittedAnswerError("Invalid numeric array") from exc
    if x.shape!=shape or x.dtype.kind not in 'fiu' or not np.isfinite(x).all():
        raise SubmittedAnswerError('Invalid array shape, type, or value')
    return x.astype(float)

def judge_laser(m,witness,output):
    if not isinstance(output,dict) or not {'trapezoid_parameters','target_redistribution','modal_intensities','times'} <= set(output):
        raise SubmittedAnswerError('Missing laser output fields')
    try:
        plan=require_array(output['trapezoid_parameters'],(4,))
        axis=require_array(output['target_redistribution'],(4,))
        pred=require_array(output['modal_intensities'],(301,3))
        t=require_array(output['times'],(301,))
        if np.max(abs(axis))>1 or abs(sum(axis))>1e-9 or np.max(abs(t-np.linspace(0,m.END,301)))>1e-10:
            raise SubmittedAnswerError('Invalid distribution or output times')
        start,ramp,plateau,gain=plan
        if (min(start,plateau,gain)<0 or ramp<=0 or min(np.array(witness['common_pump'])+gain*axis)<0
            or gain>1.2 or gain/ramp>m.MAX_SLEW or gain*(ramp+plateau)>m.DOSE
            or m.corners(plan)[-1]>witness['hold']):
            raise SubmittedAnswerError('Illegal pump')
    except SubmittedAnswerError:
        return {'passed':False,'reason':'invalid_output'}
    t,actual=m.independent(witness,plan,.06,axis)
    g,o,q=m.metrics(witness,t,actual[:,None,:])
    error=float(np.max(abs(pred-actual[:,:3])))
    return {'passed':bool(g[0]>.67 and o[0]<.44 and q[0]<4.5 and error<.07),
            'target_hold_min':float(g[0]),'competing_hold_max_ratio':float(o[0]),
            'integrated_competition':float(q[0]),'trajectory_max_abs_error':error}

SCOUT = np.array([0., .03, .06, .09, .12, .15])
AFTER = np.array([.15, .30, .45, .60, .75])
DEPLETE = .18
LOG_NOISE = .002


def passive_motion(apparatus, initial, times):
    from scipy.integrate import solve_ivp
    overlap = np.asarray(apparatus["overlap"])
    decay = np.asarray(apparatus["decay"])
    relaxation = np.asarray(apparatus["relaxation"])
    pump = np.asarray(apparatus["common_pump"])

    def rate(_time, state):
        light, carrier = state[:3], state[3:]
        return np.r_[(overlap@carrier-decay)*light+.00015,
                     (pump-carrier)/relaxation-.65*carrier*(light@overlap)]

    shot = solve_ivp(rate,(times[0],times[-1]),initial,t_eval=times,
                     method="DOP853",rtol=2e-10,atol=2e-12,max_step=.037)
    if not shot.success:
        raise RuntimeError("trusted optical readout integration failed")
    return shot.y.T


def make_case(seed):
    raw = physics.public_case(seed)
    apparatus = {key:value for key,value in raw.items() if key!="initial"}
    rng = np.random.default_rng(seed+993991)
    overlap = np.asarray(apparatus["overlap"])
    null = np.linalg.svd(overlap,full_matrices=True)[2][-1]
    null *= .35/abs(null).max()
    carriers = rng.uniform(.86,1.32,4) + float(rng.choice([-1,1]))*rng.uniform(.74,1.)*null
    initial = np.r_[raw["initial"][:3],carriers]
    scout = passive_motion(apparatus,initial,SCOUT)
    noise = np.random.default_rng(seed+300927)
    scout_powers = scout[:,:3]*np.exp(noise.normal(0,LOG_NOISE,(len(SCOUT),3)))
    independent_start = passive_motion(apparatus,initial,np.array([0.,.75]))[-1]
    transfer = dict(region=int(rng.integers(4)),fraction=float(rng.uniform(.25,.48)))
    public = apparatus | dict(stage="design",scout_times=SCOUT.tolist(), readout_times=AFTER[1:].tolist(),
                              permitted_depletion_fraction=DEPLETE,scout_modal_powers=scout_powers.tolist())
    truth = apparatus | dict(scout_end=scout[-1],initial=np.r_[independent_start,0.].tolist(),
                             transfer_depletion=transfer,readout_noise=noise.normal(0,LOG_NOISE,(len(AFTER)-1,3)))
    return public,truth


def validate_plan(plan, public):
    if (not isinstance(plan,dict) or set(plan)!={"probe_region"} or type(plan["probe_region"]) is not int
            or not -1<=plan["probe_region"]<=3):
        raise SubmittedAnswerError("expected one probe_region in -1 through 3")


def measure(plan, truth, public):
    slot = plan["probe_region"]
    state = truth["scout_end"].copy()
    if slot >= 0:
        state[3+slot] *= 1-DEPLETE
    readout = passive_motion(truth,state,AFTER)[1:,:3]*np.exp(truth["readout_noise"])
    return public | dict(stage="reconstruct", probe_region=slot,
                         readout_modal_powers=readout.tolist(),
                         transfer_depletion=truth["transfer_depletion"])


def score(out, truth, public):
    allowed = {"trapezoid_parameters","target_redistribution","times",
               "modal_intensities","transfer_modal_intensities"}
    if not isinstance(out,dict) or set(out)!=allowed:
        raise SubmittedAnswerError("wrong reconstruction output keys")
    nominal = judge_laser(physics,truth,out)
    if "reason" in nominal:
        return nominal
    control = np.asarray(out["trapezoid_parameters"])
    axis = np.asarray(out["target_redistribution"])
    predicted = require_array(out["transfer_modal_intensities"],(301,3))
    altered = np.array(truth["initial"])
    transfer = truth["transfer_depletion"]
    altered[3+transfer["region"]] *= 1-transfer["fraction"]
    _,reference = physics.independent(truth|{"initial":altered.tolist()},control,.06,axis)
    transfer_error = float(np.max(abs(reference[:,:3]-predicted)))
    nominal["transfer_max_abs_error"] = transfer_error
    nominal["passed"] &= transfer_error < .040
    return nominal
