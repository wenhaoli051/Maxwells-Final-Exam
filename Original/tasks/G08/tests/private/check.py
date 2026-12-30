import sys,json
from pathlib import Path
import numpy as np
from receiver import acquire,angular

def read(s):
    ans={}
    for f in ('run.py','answer.npz','report.md'):assert (s/f).stat().st_size
    with np.load(s/'answer.npz',allow_pickle=False) as f:
        for k,sh in dict(design=(7,9,3),field=(22,5,144,2),amplitude=(22,5,171,2),power=(22,5,171),decoder=(3,5,7,7)).items():
            a=f[k]
            assert a.shape==sh and a.dtype.kind==('c' if k in ('field','amplitude') else 'f') and np.isfinite(a).all() and abs(a).max()<1e5
            ans[k]=a
    X=ans['design']
    assert np.max(abs(X*100-np.round(X*100)))<1e-6
    for v in X:
        u=v[:np.count_nonzero(v[:,2])]
        assert len(u)>0 and np.all(v[len(u):]==0)
        r,w,h=u.T
        assert min(h)>=.45 and max(h)<=1.95 and min(w)>=.35 and max(w)<=3.0
        assert r[0]-w[0]/2>=.19-1e-8 and r[-1]+w[-1]/2<=18.+1e-8
        assert np.all(np.diff(r)-.5*(w[:-1]+w[1:])>=.32-1e-8)
    return ans
def audit(a):
    X=a['design'];D=a['decoder'][0]
    metrics={};bad=[]
    def test(k,x,limit):
        v=float(np.max(abs(x)))
        metrics[k]=v
        if v>limit:bad.append(k)
    def result():return dict(score=int(not bad),failed=bad,metrics=metrics)
    F,P=angular(a['field'])
    test('angular',F-a['amplitude'],.001)
    test('power',P-a['power'],.001)
    test('normalisation',F[0,:,0,0]-1.,.002)
    test('nominal inverse',D@P[1:8].transpose(1,0,2)[:,:,40:161:20]-np.eye(7),.003)
    if bad:return result()
    states=[(0.,0.),(.035,-.04),(-.035,.04),(.035,.04),(-.035,-.04),(.021,-.013),(-.017,.037)]
    jobs=[[]]+[[(float(r),float(w+b),float(h+d)) for r,w,h in rows if h] for b,d in states for rows in X]
    raw,drift=acquire(jobs,22)
    factor=angular(raw[:1])[0][0,:,0,0]
    raw=raw/factor[None,:,None,None]
    C,Y=angular(raw)
    def rel(U,V):return np.linalg.norm((U-V).reshape(22,5,-1),axis=-1)/np.linalg.norm(V.reshape(22,5,-1),axis=-1)
    test('field',rel(a['field'],raw[:22]),.015)
    test('radiation',rel(a['amplitude'],C[:22]),.015)
    test('sensitivity',rel(a['power'],Y[:22]),.025)
    Y=Y[1:].reshape(len(states),7,5,171).transpose(0,2,1,3)
    M=Y[:,:,:,40:161:20]
    diag=M.diagonal(axis1=2,axis2=3)
    metrics['weakest']=float(diag.min())
    if diag.min()<.00065:bad.append('weak angle')
    test('mixing',(M.sum(axis=3)-diag)/np.maximum(diag,1e-10),6.75)
    test('noise',np.linalg.norm(D,axis=(-1,-2))/np.sqrt(7),900)
    test('closed loop',D@M[0]-np.eye(7),.014)
    test('print bias',D@M[1:]-np.eye(7),.25)
    for v in [-1.,-.72,-.25,.41,.80,1.]:
        U=D+v*a['decoder'][1]+v*v*a['decoder'][2]
        A=angular(raw[1:],np.arange(20,81,10)+.5*v)[1].reshape(len(states),7,5,7).transpose(0,2,1,3)
        test('pointing'+str(v),U@A-np.eye(7),.39)
        test('gain'+str(v),np.linalg.norm(U,axis=(-1,-2))/np.sqrt(7),1150)
    return result()
if __name__=='__main__':
    try:data=read(Path(sys.argv[1]))
    except (OSError,ValueError,IndexError,KeyError,AssertionError,TypeError):
        print(json.dumps(dict(score=0,failed=['submission or invalid dimensions'])))
    else:print(json.dumps(audit(data),allow_nan=False))
