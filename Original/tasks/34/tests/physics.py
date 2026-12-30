'''Spatial gain competition and transient switching experiment.'''
import argparse
import itertools
import json
from pathlib import Path
from time import perf_counter
import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import least_squares

END = 18.
STEP = .06
MAX_SLEW = .62
DOSE = 8.2
TELEMETRY_TIMES = np.linspace(0.,1.4,13)

def public_case(seed):
    rng=np.random.default_rng(seed)
    profiles=np.array([[1.7,1.3,.65,.35],[.35,.62,1.30,1.73],[.78,1.26,1.25,.71]])
    profiles*=rng.uniform(.93,1.07,profiles.shape)
    profiles/=profiles.sum(axis=1,keepdims=True)
    target=seed % 2
    hold = (10.5, 12., 13.5, 15.)[(seed//3)%4]
    init=np.array([.12,.12,.015])
    init[1-target]=rng.uniform(.43,.72)
    init[target]=rng.uniform(.026,.065)
    reservoir=rng.uniform(.64,1.52,4)
    tau=rng.uniform(1.3,4.2,4)
    return {'overlap': profiles.tolist(), 'decay': [1.0,1.01,1.30],
            'relaxation': tau.tolist(), 'target':target,
            'initial': np.r_[init,reservoir,0.].tolist(), 'common_pump':[1.65]*4, 'hold':hold}

def direction(case):
    w=np.array(case['overlap'])
    d=w[case['target']]-w[1-case['target']]
    d=d-d.mean()
    return d/max(abs(d))




def corners(plan):
    start, ramp, plateau, gain=plan
    return [start,start+ramp,start+ramp+plateau,start+2*ramp+plateau]

def envelope(t, plan):
    start, ramp, plateau, gain=plan.T
    x=np.minimum((t-start)/ramp,(start+2*ramp+plateau-t)/ramp)
    return gain*np.clip(x,0.,1.)



def metrics(case,t,trace):
    mask=t>=case['hold']
    idx=case['target']
    good=trace[mask,:,idx]
    other=trace[mask,:,:3].sum(axis=2)-good
    return good.min(axis=0),(other/(good+1e-13)).max(axis=0),trace[-1,:,7]




def independent(case, plan, step, axis=None):
    w=np.array(case['overlap'])
    tau=np.array(case['relaxation'])
    decay=np.array(case['decay'])
    init=np.array(case['initial'])
    bias=np.array(case['common_pump'])
    axis=direction(case) if axis is None else np.asarray(axis)
    target=case['target']
    def rhs(t,y):
        pump=bias+axis*float(envelope(t,plan[None,:])[0])
        stim=y[3:7]*(y[:3]@w)
        return np.r_[y[:3]*(w@y[3:7]-decay)+1.5e-4,
                     (pump-y[3:7])/tau-.65*stim,
                     (sum(y[:3])-y[target]) if t>=10 else 0.]
    t=np.linspace(0,END,int(round(END/step))+1)
    s=solve_ivp(rhs,(0.,END),init,method='DOP853',rtol=2e-9,atol=2e-11,max_step=.14,t_eval=t)
    if not s.success:
        raise RuntimeError(s.message)
    return t,s.y.T




