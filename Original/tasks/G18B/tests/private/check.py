"""Hardware and link replay from design arrays only."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
from pathlib import Path
import sys,json,numpy as np
from material import reconstruct
I=np.eye(4,dtype=complex)
here=Path(__file__).resolve().parent

def read(folder):
    for name in ('run.py','report.md','answer.npz'):
        p=folder/name
        if not p.is_file() or p.is_symlink() or not p.stat().st_size:raise ValueError(name)
    shapes=dict(device=(3,),mask=(28,3),coeff=(3,4,4),basis=(3,2,4,4),
                power=(3,28,4),chip=(3,4,4),span=(3,9,4,4),prop=(3,9,2,3,4,4))
    for tag in ('','coarse_'):
        shapes.update({tag+k:s for k,s in dict(neff=(1,),mode=(9,7),temp=(4,13,5),phase=(4,4)).items()})
    out={}
    with np.load(p,allow_pickle=False) as Z:
        for k,s in shapes.items():
            a=Z[k]
            t='c' if k in ('basis','chip','span','prop') else 'f'
            if a.dtype.kind!=t or a.shape!=s or not np.isfinite(a).all() or abs(a).max()>1.e7:
                raise ValueError(k)
            out[k]=a.astype(complex if t=='c' else float)
    return out

def circuit(mask,phase,power,offset=0.,gain=1.):
    # Build directly in the physical port basis, rows mixed before heating.
    U=I.copy()
    for row,h in zip(mask,power):
        for a,s in enumerate(row):
            if s==0:continue
            theta=s*(np.pi/4+offset)
            z=U[a:a+2].copy()
            U[a:a+2]=np.cos(theta)*z+1j*np.sin(theta)*z[::-1]
        U=np.diag(np.exp(1j*gain*(phase@h)))@U
    return U

def adj(x):return x.conj().swapaxes(-1,-2)
def span(B,C,x,e=0.,f=0.):
    a,h,t,d=C.T
    x=np.atleast_1d(x)[:,None]
    Z=np.exp(a+e+h*x+1j*x*(t+f+d*x/2))
    S,V=B
    return (S*Z[:,None,:])@adj(V),(S*(Z*(h+1j*(t+f+d*x)))[:,None,:])@adj(V)

def repeated(U,X,Y,n):
    M=U@X
    Z=np.linalg.matrix_power(M,n)
    P=np.broadcast_to(I,Z.shape)
    N=np.zeros_like(Z)
    d=np.zeros_like(Z)
    for k in range(n):
        N+=P@adj(P)
        d+=P@(U@Y)@np.linalg.matrix_power(M,n-k-1)
        P=P@M
    G=-40j*np.linalg.solve(Z,d)
    G-=I*np.trace(G,axis1=-2,axis2=-1)[:,None,None]/4
    return np.stack([Z,G,N],axis=1)

def mag(x):return np.linalg.svd(x,compute_uv=False)[...,0]
def residual(X):
    tr=np.trace(X,axis1=-2,axis2=-1)
    return mag(X-I*np.exp(1j*np.angle(tr))[...,None,None])

def assess(folder):
    a=read(folder)
    fail=[];metrics={}
    def result():return dict(score=int(not fail),metrics=metrics,failed=fail)
    def test(key,err,limit):
        r=float(np.max(abs(np.asarray(err))))
        if not np.isfinite(r):raise ArithmeticError(key)
        metrics[key]=max(metrics.get(key,0.),r)
        if r>limit and key not in fail:fail.append(key)
    g=a['device'];mask=a['mask'];P=a['power']
    if (g<[4.,27.,4.]).any() or (g>[5.6,37.,8.]).any():fail.append('geometry')
    if not np.isin(mask,[-1.,0.,1.]).all() or np.any(mask[:,1:]*mask[:,:-1]!=0):fail.append('couplers')
    if P.min()<0 or P.max()>300 or P.sum((1,2)).max()>17000:fail.append('heat')
    test('unitaries',adj(a['basis'])@a['basis']-I,.000003)
    test('trace',a['coeff'].sum(axis=1),.00001)
    if np.any(np.diff(a['coeff'][:,:,0],axis=1)<=0):fail.append('ordering')
    if fail:return result()
    with np.load(here/'truth.npz',allow_pickle=False) as t:ref=dict(t)
    test('parameters',a['coeff']-ref['coeff'],.00065)
    if fail:return result()
    fields=reconstruct(g)
    for tag,s in [('',1),('coarse_',10)]:
        for k,lim in [('mode',.00013),('temp',.00045),('neff',.00001),('phase',.000005)]:
            test(tag+k,a[tag+k]-fields[k],s*lim)
    if fail:return result()
    x=np.linspace(-1.,1.,9)
    rng=np.random.default_rng(7882409)
    for j in range(3):
        W=circuit(mask,a['phase'],P[j])
        test('processor',W-a['chip'][j],.00006)
        X,Y=span(a['basis'][j],a['coeff'][j],x)
        test('span',X-a['span'][j],.00005)
        B,C=ref['basis'][j],ref['coeff'][j]
        X0,_=span(B,C,x)
        ph=np.exp(1j*np.angle((X*X0.conj()).sum((1,2))))
        test('channel recovery',X-X0*ph[:,None,None],.00065)
        for k,n in enumerate((4,12)):
            E=repeated(W,X,Y,n)-a['prop'][j,:,k]
            test('physical record',E/np.array([1.,200.,12.])[:,None,None],.00015)
        if fail:return result()
        for l in range(20):
            e=rng.uniform(-.023,.023,4);f=rng.uniform(-.31,.31,4)
            e-=e.mean();f-=f.mean()
            if l==0:delta=0.;gain=1.;e=f=0.
            elif l<=4:
                delta=.009*(-1 if l%2 else 1)
                gain=1.+.015*(-1 if l<=2 else 1)
            else:
                gain=rng.uniform(.985,1.015);delta=rng.uniform(-.009,.009)
            W=circuit(mask,fields['phase'],P[j],delta,gain)
            Q,R=span(B,C,np.r_[x,rng.uniform(-1,1,37)],e,f)
            for n in (4,8,12):
                Z,D,N=repeated(W,Q,R,n).transpose(1,0,2,3)
                tag='joint' if l else 'nominal'
                test(tag+' field',residual(Z),.065 if l else .021)
                test(tag+' delay ps',mag(D),34. if l else 10.)
                test(tag+' noise',np.linalg.eigvalsh(N/n)[:,-1],1.45 if l else 1.34)
    return result()

if __name__=='__main__':
    try:ans=assess(Path(sys.argv[1]))
    except Exception as err:ans=dict(score=0,metrics={},failed=[type(err).__name__])
    print(json.dumps(ans,allow_nan=False))
