"""Independent equilibrium scattering and over-damped relaxation audit."""
import os
for k in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[k]='1'
from pathlib import Path
import sys,json,zipfile
import numpy as np
from maxwell import probes,spectrum,transport

fields=dict(spectrum=(2,24,2,4),traces=(3,13,2,2),electrostatic=(13,))
shapes=dict(thickness=(12,),material=(12,),texture=(12,),order=(3,2,24),steps=(3,2,24))
for pre in ('','coarse_'):shapes.update({pre+k:v for k,v in fields.items()})

def load(path):
    for name in ('run.py','report.md','answer.npz'):
        f=path/name
        if f.is_symlink() or not f.is_file() or not f.stat().st_size:raise ValueError(name)
    with zipfile.ZipFile(f) as z:
        names=z.namelist()
        if len(names)>32 or len(names)!=len(set(names)) or f.stat().st_size>2_000_000 or sum(
           t.file_size for t in z.infolist())>2_000_000:raise ValueError('archive')
    out={}
    with np.load(f,allow_pickle=False) as z:
        for k,shape in shapes.items():
            typ='complex128' if k.endswith('spectrum') or k in ('texture','order') else 'float64'
            z0=z[k]
            if z0.shape!=shape or z0.dtype!=np.dtype(typ) or not np.isfinite(z0).all() or abs(z0).max()>1.e5:
                raise ValueError(k)
            out[k]=z0
    h=out['thickness']
    if h.min()<.020 or h.max()>.160:raise ValueError('thickness')
    if not np.array_equal(np.sort(out['material']),np.repeat(np.arange(4),3)):raise ValueError('inventory')
    if abs(out['texture']).max()>.37+1.e-12:raise ValueError('texture')
    return out

def audit(path):
    metrics={};failed=[]
    def upper(k,x,b):
        v=float(np.max(abs(np.asarray(x))))
        if not np.isfinite(v):raise ArithmeticError(k)
        metrics[k]=max(v,metrics.get(k,v))
        if v>b and k not in failed:failed.append(k)
    def lower(k,x,b):
        v=float(np.min(x))
        if not np.isfinite(v):raise ArithmeticError(k)
        metrics[k]=min(v,metrics.get(k,v))
        if v<b and k not in failed:failed.append(k)
    def functionality(H,order,step):
        W=order[0]
        lower('alignment',abs(W),.70)
        shifts=np.angle(np.roll(W,-1,axis=1)*W.conj())/(2*np.pi)
        upper('angular jump',shifts,.37)
        upper('winding',shifts.sum(axis=1)-np.array([1,-1]),.001)
        turns=step[0].sum(axis=1)
        lower('positive',turns[0],.84)
        lower('negative',-turns[1],.84)
        upper('overturn',turns-[1.,-1.],.16)
        a=H[:,:,:,0]
        cancellation=1-abs(a.sum(axis=2)).sum(axis=1)/abs(a).sum(axis=(1,2))
        lower('competition',cancellation,.06)
    try:
        row=load(path)
        t=row['thickness']
        ids=row['material'].astype(int)
        z=row['texture']
        cold=probes(t,ids,z)
        for pre,h in (('',1.),('coarse_',10.)):
            for k,u in cold.items():upper(pre+k,row[pre+k]-u,.00002*h)
        if not failed:
            for i,case in enumerate(((0.,0.,0.),(-.92,.67,1.),(.74,-1.,-.55),(1.,.83,-.84))):
                H=spectrum(t,ids,z,*case)
                order,steps=transport(H)
                if i==0:
                    for pre,h in (('',1.),('coarse_',6.)):
                        delta=row[pre+'spectrum']-H
                        upper(pre+'spectrum',np.linalg.norm(delta,axis=(-2,-1))/
                              np.maximum(1.e-9,np.linalg.norm(H,axis=(-2,-1))),.0015*h)
                    upper('order',order-row['order'],.018)
                    upper('steps',steps-row['steps'],.010)
                functionality(H,order,steps)
                if failed:break
    except Exception as exc:failed.append(type(exc).__name__+' '+str(exc)[:120])
    return dict(score=int(not failed),metrics=metrics,failed=failed)

if __name__=='__main__':
    with np.errstate(over='raise',divide='raise',invalid='raise'):
        result=audit(Path(sys.argv[1]))
    print(json.dumps(result,allow_nan=False))
