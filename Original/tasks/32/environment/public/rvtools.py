"""Command line inspection and irregular time-series analysis for instrument packets."""
import sys,json
import numpy as np
from scipy.signal import lombscargle

def powers(t,y,periods):
    x=np.asarray(y)-np.mean(y)
    return lombscargle(np.asarray(t),x,2*np.pi/periods,normalize=True)

def describe(d):
    w=np.array(d['science'])
    p=np.array(d['pixels'])
    f=1.-w
    return dict(stage=d['stage'],visits=d['times'],comb_footprints=d['cal_x'],
                equivalent_width_px=f.sum(-1).tolist(),
                first_moment_mps=(d['scale']*(f@p)/f.sum(-1)).tolist())

if __name__=='__main__':
    if sys.argv[1]=='inspect':
        with open(sys.argv[2],encoding='utf8') as file:result=describe(json.load(file))
    elif sys.argv[1]=='periods':
        t,y=np.loadtxt(sys.argv[2],unpack=True)
        p=np.geomspace(10.,500.,4096)
        result=dict(days=p.tolist(),power=powers(t,y,p).tolist())
    else:raise SystemExit('inspect INPUT.json OUTPUT.json or periods TIMESERIES.txt OUTPUT.json')
    with open(sys.argv[3],'w',encoding='utf8') as file:json.dump(result,file,allow_nan=False)
