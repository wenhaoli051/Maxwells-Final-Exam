"""Finite-volume thermal test bench for an arbitrary dimensionless test line.
Usage: python heatline.py demo_line.json result.json

Use a unit-length rod with unit volumetric heat capacity and insulated ends.
Enter the number n of equal volumes (4..128), conductivity k, a uniform
substrate leakage rate, a dwell duration dt, one initial temperature per
volume and one heating power density per volume per dwell. The source is
piecewise constant over a dwell. Output samples include the initial state.
This idealized fixture does not implement any device used for evaluation.
"""
import json
import sys
import numpy as np
from scipy.linalg import expm

def simulate(config):
    n=config['n']
    if type(n)!=int or not 4<=n<=128:raise ValueError('n must be an integer in [4,128]')
    dt=config['dt']
    k=config['conductivity']
    a=config['leakage']
    y=np.asarray(config['initial'],float)
    q=np.asarray(config['sources'],float)
    if not (np.isfinite([dt,k,a]).all() and dt>0 and k>0 and a>=0):raise ValueError('invalid material or time')
    if y.shape!=(n,) or q.ndim!=2 or q.shape[1]!=n or not np.isfinite(q).all() or not np.isfinite(y).all():
        raise ValueError('need n initial values and one row of n source values per dwell')
    D=np.diff(np.eye(n),axis=0)*n
    J=-k*D.T@D-a*np.eye(n)
    system=np.zeros((2*n,2*n))
    system[:n,:n]=J
    system[:n,n:]=np.eye(n)
    step=expm(dt*system)[:n]
    record=[y]
    for source in q:
        y=step@np.r_[y,source]
        record.append(y)
    return dict(x=((np.arange(n)+.5)/n).tolist(),times=(dt*np.arange(len(record))).tolist(),
                temperature=np.stack(record).tolist())

if __name__=='__main__':
    with open(sys.argv[1],encoding='utf8')as f:task=json.load(f)
    with open(sys.argv[2],'w',encoding='utf8')as f:json.dump(simulate(task),f,allow_nan=False,indent=2)
