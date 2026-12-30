"""Reconstruct the oscillator and independently test stability and pulse recovery."""
import os
for key in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
from pathlib import Path
import sys,json,zipfile
import numpy as np
from section import simulate
from flow import K,nu,omega,cycle,features,autocorrelation,output,shape_score

metrics,failed = {},[]
shapes = dict(guide=(5,),settings=(6,),mirror=(2,35),pulse=(35,),neff=(3,3),mode=(3,9,9),
              parameters=(3,5),incident=(3,2,512),returned=(3,35),extracted=(2,512),
              autocorrelation=(2,5,33),tangent=(70,70),response=(3,70),recovery=(9,35))
complex_keys = {'mirror','pulse','incident','returned','extracted','response','recovery'}


def need(v,label):
    if not v:
        raise ValueError(label)


def record(name,x,lo=-np.inf,hi=np.inf):
    value = float(x)
    need(np.isfinite(value),name)
    metrics[name] = value
    if not lo<=value<=hi:
        failed.append(name)


def relative(a,b):
    return np.linalg.norm(a-b)/max(1.e-14,np.linalg.norm(b))


def bounds(a,low,high):
    return np.all(a>=np.array(low)-1.e-11) and np.all(a<=np.array(high)+1.e-11)


def read(p):
    for key in ('answer.npz','report.md','run.py'):
        f = p/key
        need(f.is_file() and not f.is_symlink() and f.stat().st_size>0,key)
    f = p/'answer.npz'
    need(f.stat().st_size<8_000_000,'file size')
    with zipfile.ZipFile(f) as bag:
        names = bag.infolist()
        need(len(names)<64 and sum(a.file_size for a in names)<8_000_000,'archive size')
        need(len(names)==len(set(a.filename for a in names)),'duplicate')
    data = {}
    with np.load(f,allow_pickle=False) as z:
        for key,shape in shapes.items():
            a = z[key]
            typ = np.complex128 if key in complex_keys else np.float64
            need(a.shape==shape and a.dtype==typ and np.isfinite(a).all() and
                 np.max(abs(a))<1.e8,key)
            data[key] = a
    return data


def constraints(d):
    W,w,H,h,B = d['guide']
    need(bounds(d['guide'],[1.48,1.05,.16,.12,.68],[1.95,1.65,.24,.19,1.30])
         and W-w>=.16-1.e-12 and B<=w-.15+1.e-12,'ridge bounds')
    need(bounds(d['settings'],[.30,12.,2.,-1.,-np.pi,-2.],[.50,90.,22.,1.,np.pi,2.]),'settings')
    for r in d['mirror']:
        p = abs(r)**2
        need(.46-1.e-12<=p.max()<=.94+1.e-12,'peak reflectivity')
        mean = np.sum(nu[K]*p)/p.sum()
        sigma = np.sqrt(np.sum((nu[K]-mean)**2*p)/p.sum())
        rough = np.sum(abs(np.diff(np.r_[0.,r,0.]))**2)/p.sum()
        need(bounds([mean,sigma,rough],[.43,.11,0.],[.69,.26,.40]),'spectral profile')
    E = np.sum(abs(d['pulse'])**2)
    need(1.e-9<E<1.e5,'nonzero finite pulse')
    initial = np.zeros(512,complex)
    initial[K] = d['pulse']
    I = abs(np.fft.fft(initial))**2
    record('input_tail',I[49:-48].sum()/I.sum(),hi=.025)


def stability(d,test):
    J = test['tangent']
    x = d['pulse']
    record('tangent_error',relative(d['tangent'],J),hi=.012)
    record('response_error',max(relative(a,b) for a,b in zip(d['response'],test['response'])),hi=.029)
    neutral = np.column_stack([1j*x,1j*omega[K]*x])
    Q,_ = np.linalg.qr(np.vstack([neutral.real,neutral.imag]),mode='complete')
    record('neutral_error',np.linalg.norm(J@Q[:,:2]-Q[:,:2]),hi=.012)
    restricted = Q[:,2:].T@J@Q[:,2:]
    record('transverse_radius',abs(np.linalg.eigvals(restricted)).max(),hi=.92)
    record('six_round_norm',np.linalg.norm(np.linalg.matrix_power(restricted,6),ord=2))


def satellite(d,nominal):
    x,R,s = d['pulse'],d['mirror'],d['settings']
    recovered,shape,declared = [],[],[]
    for case,(lag,amp) in enumerate([(10.,.22j),(8.64,.19*np.exp(.37j)),(11.57,.236*np.exp(-2.13j))]):
        y = x*(1+amp*np.exp(1j*omega[K]*lag))
        path = [y]
        for n in range(8):
            y = cycle(y,nominal,s,R,steps=320)['next']
            path.append(y)
        if case==0:
            declared = np.stack(path)
        recovered.append(abs(np.sum(abs(y)**2)/np.sum(abs(x)**2)-1))
        shape.append(shape_score(x,y))
    record('recovery_evidence',relative(d['recovery'],declared),hi=.018)
    record('recovery_energy',max(recovered),hi=.067)
    record('recovery_shape',min(shape),lo=.986)


def verify(d):
    constraints(d)
    x,R,s = d['pulse'],d['mirror'],d['settings']
    states = [(0.,0.),(-1.,1.),(1.,-1.),(-1.,-1.),(1.,1.),(-.39,.61),(.74,-.32)]
    profiles = {u:simulate(d['guide'],u) for u,_ in states}
    for j,(key,limit) in enumerate([('neff',.00015),('mode',.003),('parameters',.002)]):
        truth = np.stack([profiles[u][j] for u,v in states[:3]])
        if key=='parameters':
            error = np.max(abs(d[key]-truth)/np.maximum(abs(truth),.05))
        else:
            error = relative(d[key],truth)
        record(key+'_error',error,hi=limit)
    outputs,records = [],[]
    for i,(u,v) in enumerate(states):
        result = cycle(x,profiles[u][2],s,R,.012*v,linear=i==0,steps=480 if i==0 else 360)
        if i<3:
            records.append(result)
        y = result['next']
        radiated = output(result['incident'],R,s[3])
        E,W,B,tail = features(radiated)
        if i==0:
            record('round_trip_closure',relative(y,x),hi=.00075)
            record('nominal_pJ',E.min(),lo=25.)
            record('nominal_fraction',W.min(),lo=.56)
            record('spectrum_error',relative(d['extracted'],radiated),hi=.005)
            record('autocorrelation',np.max(abs(d['autocorrelation']-autocorrelation(radiated))),hi=.006)
            raw = output(result['incident'],R,0.)
            record('uncompressed_pedestal',np.max(np.sum(abs(np.fft.fft(raw,axis=-1))[:,82:-81]**2,
                   axis=1)/(512*E)),hi=.025)
            stability(d,result)
        outputs.append([E.min(),W.min(),B.min(),tail.max(),shape_score(x,y),
                        abs(np.sum(abs(y)**2)/np.sum(abs(x)**2)-1.)])
    outputs = np.array(outputs)
    record('minimum_pJ',outputs[:,0].min(),lo=21.)
    record('compressed_fraction',outputs[:,1].min(),lo=.46)
    record('bandwidth_THz',outputs[:,2].min(),lo=.42)
    record('edge_fraction',outputs[:,3].max(),hi=.00055)
    record('return_overlap',outputs[:,4].min(),lo=.90)
    record('return_energy_error',outputs[:,5].max(),hi=.32)
    for submitted,key in [('incident','incident'),('returned','next')]:
        record(submitted+'_error',max(relative(a,r[key]) for a,r in zip(d[submitted],records)),hi=.009)
    satellite(d,profiles[0.][2])


if __name__=='__main__':
    try:
        with np.errstate(over='raise',invalid='raise',divide='raise'):
            verify(read(Path(sys.argv[1])))
    except Exception as exc:
        failed.append(type(exc).__name__+' '+str(exc)[:128])
    print(json.dumps(dict(score=int(not failed),metrics=metrics,failed=failed),allow_nan=False))
