"""Independent vector fields, attainable coupling and driven-channel verification."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import numpy as np
from scipy.optimize import linprog
from scipy.linalg import expm
from vector import Domain
import sys,json
from pathlib import Path

def read(path):
    for k in ('run.py','report.md','answer.npz'):
        f=path/k
        if not f.is_file() or f.is_symlink() or not f.stat().st_size:raise ValueError(k)
    shapes=dict(height=(12,),cap=(1,),blend=(12,4,2),unit=(2,),pump=(2,),link=(3,2,5,3,2,2))
    for tag in ('','coarse_'):
        shapes.update({tag+k:v for k,v in dict(wave=(3,2),light=(3,2,12,9,3),freq=(3,4),
                     sound=(3,4,12,8,3),force=(3,4,2)).items()})
    out={}
    with np.load(f,allow_pickle=False) as z:
        for k,s in shapes.items():
            a=z[k]
            if a.shape!=s or a.dtype.kind!=('c' if k=='link' else 'f') or not np.isfinite(a).all() or abs(a).max()>1.e7:
                raise ValueError(k)
            out[k]=a.astype(complex if k=='link' else float)
    return out

def optimum(A):
    # Independent coordinates: half-sum and half-difference bounded by 0.7.
    X=np.kron(np.eye(48),np.array([[1.,1.],[1.,-1.]]))
    J=X.reshape(12,4,2,96)
    D=np.concatenate([X,np.diff(J,axis=0).reshape(-1,96)/.9,np.diff(J,axis=1).reshape(-1,96)/.9])
    constraints=np.c_[np.vstack([D,-D]),np.zeros(2*len(D))]
    best=0.
    for s in [1.,-1.]:
        signs=np.array([1.,s])
        C=[]
        for W in A.reshape(3,4,2,96):
            Z=W@X
            for k in (0,1):
                t=signs[k]*Z[k,k]
                C.append(np.r_[-t,1.])
                for i in set(range(4))-{k}:
                    C.extend([np.r_[Z[i,k]-.006*t,0.],np.r_[-Z[i,k]-.006*t,0.]])
        r=linprog(np.r_[np.zeros(96),-1.],A_ub=np.vstack([constraints,C]),
                  b_ub=np.r_[np.ones(len(constraints)),np.zeros(len(C))],
                  bounds=[(-.7,.7)]*96+[(0.,1.)],method='highs-ds')
        if not r.success:raise ArithmeticError('bound')
        best=max(best,-r.fun)
    return best

def transfer(f,B):
    rates=np.array([.0028,.0032,.0035,.004])
    C=(B*np.exp(1j*np.array([0.,.6]))).T
    def generator(x):
        H=rates/(rates+1j*(x-f))
        G=(C*H)@C.conj().T-.06*np.eye(2)
        Q=(C*(2*np.array([101.,88.,95.,106.])*H.real))@C.conj().T
        return G,Q
    z,w=np.polynomial.legendre.leggauss(16)
    Y=[]
    for j in (0,1):
        for offset in (-4.,-1.,0.,1.,4.):
            x=f[j]+rates[j]*offset
            G,Q=generator(x)
            T=expm(G)
            h=1.e-7
            dT=(expm(generator(x+h)[0])-expm(generator(x-h)[0]))/(2*h)
            R=1j*np.linalg.solve(T,dT)/(2*np.pi)
            E=np.stack([expm(G*((v+1)/2)) for v in z])
            N=np.einsum('k,kij,jm,klm->il',w/2,E,Q,E.conj(),optimize=True)
            Y.append([T,R,N])
    return np.array(Y).reshape(2,5,3,2,2)

def verify(path):
    a=read(path)
    metrics={};failed=[]
    def done():return dict(score=int(not failed),metrics=metrics,failed=failed)
    def test(key,x,b):
        t=float(np.max(abs(np.asarray(x))))
        if not np.isfinite(t):raise ArithmeticError(key)
        metrics[key]=max(metrics.get(key,0.),t)
        if t>b and key not in failed:failed.append(key)
    H=a['height'];t=a['cap'][0];P=a['blend']
    if not np.isin(H,[0.,1.,2.,3.]).all() or np.max(abs(np.diff(H)))>1 or not 13<=H.sum()<=28:
        failed.append('loading')
    if t<.34 or t>.46:failed.append('coating')
    if np.any(a['pump']<=0) or np.max(a['pump'])>30:failed.append('pumps')
    test('composition',P,1.0000001)
    test('mix budget',abs(P).sum(-1),1.4000001)
    test('horizontal step',np.diff(P,axis=0),.9000001)
    test('vertical step',np.diff(P,axis=1),.9000001)
    if failed:return done()
    V=Domain(H,t)
    wave,light,freq,sound,A=map(np.stack,zip(*(V.fields(7.20*(1+.013*b)) for b in (-1,0,1))))
    for i in [0,2]:
        for j in range(4):
            if (sound[i,j]*sound[1,j]).sum()<0:
                A[i,j]*=-1;sound[i,j]*=-1
    N=np.array([abs(A[1,j,j]).sum() for j in (0,1)])
    test('normalization',a['unit']/N-1,.004)
    F=np.tensordot(A,P,axes=3)
    for tag,s in (('',1.),('coarse_',20.)):
        test(tag+'wavelength',a[tag+'wave']/wave-1,.0003*s)
        test(tag+'acoustic spectrum',a[tag+'freq']/freq-1,.00025*s)
        for name,ref in [('light',light),('sound',sound)]:
            val=a[tag+name]
            signs=np.where((ref*val).sum(axis=(2,3,4))<0,-1,1)
            err=ref-signs[:,:,None,None,None]*val
            test(tag+name,np.sqrt((err**2).sum((2,3,4))/(ref**2).sum((2,3,4))),.007*s)
        test(tag+'overlap',(a[tag+'force']*signs[:,:,None]-F)/N,.003*s)
    if failed:return done()
    eta=optimum(A/N[None,None,:,None,None,None])
    J=np.min(abs(np.diagonal(F,axis1=1,axis2=2))/N)
    metrics.update(attainable=float(eta),synthesis=float(J))
    if eta<=0 or J<.94*eta:failed.append('attainable fraction')
    if failed:return done()
    def physics(f,Y,tag):
        B=Y/N*a['pump']
        for j in (0,1):
            test(tag+' leakage',np.delete(Y[:,j],j)/max(abs(Y[j,j]),1.e-13),.011 if tag else .0075)
            if abs(B[j,j])>1.2:failed.append('gain ceiling');return None
        S=transfer(f,B)
        for j in (0,1):
            T=S[j,2,0]
            test(tag+' amplitude',abs(T[j,j])-2.,.23 if tag else .17)
            test(tag+' through',abs(T[1-j,1-j])-np.exp(-.06),.12)
            test(tag+' conversion',np.diag(np.fliplr(T)),.024)
        return S
    for i in range(3):
        S=physics(freq[i],F[i],'')
        if S is not None:
            test('gain record',a['link'][i,:,:,0]-S[:,:,0],.008)
            test('delay record',a['link'][i,:,:,1]-S[:,:,1],.55)
            test('noise record',a['link'][i,:,:,2]-S[:,:,2],3.)
    if failed:return done()
    for b in (-.617,.284,.741):
        _,_,f,_,G=V.fields(7.2*(1.+.013*b))
        physics(f,np.tensordot(G,P,axes=3),'interior')
    return done()

if __name__=='__main__':
    try:r=verify(Path(sys.argv[1]))
    except Exception as e:r=dict(score=0,metrics={},failed=[type(e).__name__])
    print(json.dumps(r,allow_nan=False))
