"""Independent optical reconstruction and all-erasure statistical comparison."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
from pathlib import Path
import json,sys,zipfile
import numpy as np
from modal import chip,amplitudes,weights,predict,optimum,unpack,dark,centre

here = Path(__file__).resolve().parent


def read(folder):
    for name in ('run.py','report.md','answer.npz'):
        file = folder/name
        if file.is_symlink() or not file.is_file() or not file.stat().st_size:
            raise ValueError(name)
    target = folder/'answer.npz'
    if target.stat().st_size>8000000:
        raise ValueError('archive')
    with zipfile.ZipFile(target) as z:
        if len(z.namelist())!=len(set(z.namelist())) or sum(v.file_size for v in z.infolist())>8000000:
            raise ValueError('members')
    shapes = dict(spectra=(3,16),moments=(9,6),predicted=(12,448),separated=(9,448),
                  pattern=(2,10),select=(12,16),ports=(2,48,2),field=(2,48,9),anti=(3,6,31),
                  response=(3,12,6),reader=(3,12,6,11),covariance=(3,12,6,6))
    x = {}
    with np.load(target,allow_pickle=False) as z:
        for k,s in shapes.items():
            a = z[k]
            if k=='select':
                if a.dtype.kind not in 'iu' or not np.all((a==0)|(a==1)):
                    raise ValueError(k)
                a = a.astype(np.int64)
            else:
                dtype = 'complex128' if k in ('spectra','ports','field','anti') else 'float64'
                if a.dtype!=np.dtype(dtype):
                    raise ValueError(k)
            if a.shape!=s or not np.isfinite(a).all() or abs(a).max()>1.e12:
                raise ValueError(k)
            x[k] = a
    return x


def audit(folder):
    x = read(folder)
    with np.load(here.parent/'public/bench.npz',allow_pickle=False) as z:
        data = dict(z)
    with np.load(here/'truth.npz',allow_pickle=False) as z:
        true = dict(z)
    metrics,failed = {},[]
    def done():
        return dict(score=int(not failed),failed=sorted(set(failed)),metrics=metrics)
    def high(k,a,limit):
        y = float(np.max(np.abs(a)))
        if not np.isfinite(y):
            raise ValueError(k)
        if y>limit:
            failed.append(k)
        metrics[k] = max(metrics.get(k,y),y)
    def low(k,a,limit):
        y = float(np.min(a))
        if not np.isfinite(y):
            raise ValueError(k)
        if y<limit:
            failed.append(k)
        metrics[k] = min(metrics.get(k,y),y)
    def rel(k,v,w,b):
        high(k,np.linalg.norm(v-w)/max(1.e-15,np.linalg.norm(w)),b)
    def flux(k,masks):
        return weights(amplitudes(k,data['source'],masks,0.,true['spectra']))

    chi,T = x['spectra'],x['moments']
    P,A = x['pattern'],x['select']
    high('anchor phase',chi[:,0].imag,1.e-8)
    low('anchor sign',chi[:,0].real,1.e-10)
    low('nonnegative moments',T,-1.e-8)
    low('positive moments',np.linalg.eigvalsh(unpack(T)),-1.e-8)
    high('thickness',P[:,0]-.165,.050000001)
    mag = np.hypot(P[:,2:6],P[:,6:])
    high('modulation',abs(P[:,1])+np.sum(mag,axis=1),1.050000001)
    low('fundamental',mag[:,0],.119999999)
    high('mask balance',A.sum(1)-8,0)
    low('mask diversity',len(np.unique(A,axis=0)),12)
    if failed:
        return done()
    p0,f0,k0 = chip(data['chip'])
    p1,f1,k1 = chip(P)
    for j,(p,f) in enumerate([(p0,f0),(p1,f1)]):
        rel('ports',x['ports'][j],p,.0007)
        rel('surface fields',x['field'][j],f,.0007)
    anti = amplitudes(k0,data['source'],data['masks'],data['chirp'],chi)
    rel('anti Stokes',x['anti'],anti[:,:6],.0015)
    W = weights(anti)
    pred = predict(W,T)
    separate = T.copy()
    separate[:,3:] = 0.
    alt = predict(W,separate)[3:]
    rel('archive',x['predicted'],pred,.0005)
    rel('mixed pathways',x['separated']-x['predicted'][3:],alt-pred[3:],.001)
    for name,y,z in [('pure rms',data['pure'],pred[:3]),('mixture rms',data['mix'],pred[3:])]:
        high(name,np.sqrt(np.mean((y-z)**2/z,axis=1)),1.24)
    for a,b in zip(chi,true['spectra']):
        rel('susceptibility',a,b,.012)
    for a,b in zip(T,true['moments']):
        rel('second moments',a,b,.022)
    if failed:
        return done()

    for j,u in enumerate([0.,-1.,1.,-.73,.22,.57,-.36]):
        if j:
            k0 = chip(data['chip'],u)[2]
            k1 = chip(P,u)[2]
        if j<3:
            fit = weights(amplitudes(k1,data['source'],A,0.,chi))
            rel('response',x['response'][j],fit,.001)
        ref = [optimum(flux(k,data['masks'])) for k in [k0,k1]]
        floor = max(r[2] for r in ref)
        bound = min(np.trace(r[1]) for r in ref)
        truth = flux(k1,A)
        for drop in range(12):
            active = np.arange(12)!=drop
            if j<3:
                M = fit[active]
                D,C,_ = optimum(M)
                reader = x['reader'][j,drop]
                high('unbiased',reader@M/11.-np.eye(6),.002)
                rel('reader',reader,D,.003)
                rel('covariance',x['covariance'][j,drop],C,.003)
                rel('shot propagation',(reader*((M@centre+dark)/11))@reader.T,C,.003)
            _,cov,signal = optimum(truth[active])
            low('retained signal',signal/floor,1.)
            low('precision gain',bound/np.trace(cov),1.)
    return done()


if __name__=='__main__':
    try:
        with np.errstate(invalid='raise',divide='raise',over='raise'):
            r = audit(Path(sys.argv[1]))
    except Exception as e:
        r = dict(score=0,failed=[type(e).__name__+' '+str(e)[:96]],metrics={})
    print(json.dumps(r,allow_nan=False))
