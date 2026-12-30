"""Measured complex feedback, gain dynamics and comparable laser sweep observables."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import subprocess

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.optimize import brentq
from scipy.signal import find_peaks,peak_widths

from validate import CASES, CHANNELS, design


FSR = 1.45
C_UM_NS = 299792.458
EXTENT = 4.2*FSR
SWEEP_RATE = 3.4*FSR/480.
RAMP_NS = 2.*EXTENT/SWEEP_RATE
START_NS = 45.
STOP_NS = START_NS+RAMP_NS+30.
TIME_GRID = np.arange(round(STOP_NS/.005)+1)*.005
OPTICAL_GRID = np.linspace(-5.25*FSR,5.25*FSR,42001)
NOISE_FREQUENCIES_HZ = np.geomspace(1.e4,1.e8,17)
RESPONSE_FREQUENCIES_GHZ = np.linspace(-EXTENT,EXTENT,1201)
EXTERNAL = (0,2,4)
INTERNAL = (1,3,5,6,7)
ALPHA = 5.
KLD = 11.
GAIN = np.pi*(50.+KLD)
RATE = 2.*np.pi*KLD/np.sqrt(1.+ALPHA**2)
INVERSION = GAIN*1.e9/1.e-10
ELECTRON_CHARGE = 1.602176634e-19
ACTIVE_VOLUME = 1.e-16
PUMP = (.25*1.e-9/(ELECTRON_CHARGE*ACTIVE_VOLUME)-1.e24)/INVERSION-1.


def reflect_junction(coupler, phase_factors):
    pair=np.zeros((len(coupler),8,8),dtype=complex)
    pair[:,:4,:4]=pair[:,4:,4:]=coupler
    m=np.zeros((len(coupler),5,5),dtype=complex)
    m[:,1,2]=m[:,2,1]=phase_factors[:,0]
    m[:,0,4]=m[:,4,0]=phase_factors[:,1]
    m[:,3,3]=phase_factors[:,2]
    a=pair[:,EXTERNAL,:][:,:,EXTERNAL]
    b=pair[:,EXTERNAL,:][:,:,INTERNAL]
    c=pair[:,INTERNAL,:][:,:,EXTERNAL]
    d=pair[:,INTERNAL,:][:,:,INTERNAL]
    ring=np.linalg.solve(np.eye(5)-d@m,c)
    return a+b@m@ring,ring


def build(root):
    root=Path(root)
    layout=design(root/'design.json')
    with np.load(root/'meep'/'complex_ports.npz',allow_pickle=False) as pack:
        f,ports,ng=(np.asarray(pack[k]) for k in ('frequency_cycles_um','scattering','group_index'))
    meta=json.loads((root/'meep'/'metadata.json').read_bytes())['readout']
    positions=np.asarray(meta['reference_planes_um'],float)
    if (f.shape!=(7,) or ports.shape!=(4,4,7) or ng.shape!=(7,) or positions.shape!=(4,2)
            or not all(np.isfinite(value).all() for value in (f,ports,ng,positions)) or not (np.diff(f)>0.).all()):
        raise ValueError('The measured complex fields and local reference plane metadata do not agree')
    index=len(f)//2
    f0=f[index]
    lag=float(np.mean(ng)*(positions[2,0]-positions[0,0])/C_UM_NS)
    if not (.00010<lag<.001) or not f[0]<f0+OPTICAL_GRID[0]/C_UM_NS<f0+OPTICAL_GRID[-1]/C_UM_NS<f[-1]:
        raise ValueError('The assessment needs a positive causal transit and no optical extrapolation')
    middle=ports[...,index]
    phase=float(np.angle(ports[3,1,index]*ports[0,2,index]))
    delays=np.array([.5*(.30-.01)/FSR,1./FSR-2.*lag-.5*(.30-.01)/FSR,.01/FSR])
    factors=np.r_[np.exp(-np.pi*.0171*delays[:2]-.5j*phase),layout['mirror_field']*np.exp(1j*layout['mirror_phase_rad'])]
    slow=ports*np.exp(-2j*np.pi*(f-f0)*C_UM_NS*lag)

    def network(detuning, mirror=True, measured=False):
        u=np.atleast_1d(detuning)
        phases=np.exp(2j*np.pi*u[:,None]*delays)*factors
        if not mirror:
            phases[:,2]=0.
        base=np.broadcast_to(middle,(len(u),4,4))
        if measured:
            samples=f0+u/C_UM_NS
            if not np.isrealobj(samples) or min(samples)<f[0] or max(samples)>f[-1]:
                raise ValueError('Complex pole continuations must use the causal, not interpolated, network')
            base=np.stack([np.interp(samples,f,z.real)+1j*np.interp(samples,f,z.imag)
                           for z in slow.reshape(16,len(f))],axis=1).reshape(-1,4,4)
        return reflect_junction(base*np.exp(2j*np.pi*u*lag)[:,None,None],phases)

    actual, _ = network(OPTICAL_GRID,measured=True)
    causal, _ = network(OPTICAL_GRID)
    _,ring=network(OPTICAL_GRID,mirror=False,measured=True)
    stored=np.sum(abs(ring[:,:,0])**2,axis=1)
    k,_=find_peaks(stored,prominence=.10*np.max(stored))
    if len(k)<7:
        raise ValueError('Too few passive resonances resolved for the profile')
    widths=peak_widths(stored,k,rel_height=.5)[0]*(OPTICAL_GRID[1]-OPTICAL_GRID[0])
    lines=[*(f'{z.real!r} {z.imag!r}' for z in middle.flat),
           *(f'{d!r} {z.real!r} {z.imag!r}' for d,z in zip(delays,factors,strict=True)),repr(lag)]
    return {'network':network,'cold_center_ghz':OPTICAL_GRID[k],'cold_width_ghz':widths,'local_delay_ns':lag,
            'causal_error':float(np.max(abs(actual-causal))),
            'max_singular_value':float(np.linalg.svd(actual,compute_uv=False)[:,0].max()),
            'optics_text':'\n'.join(lines)+'\n','matrix':middle,'delays':delays,'factors':factors}


def frequency_readout(context, detuning_ghz):
    network=context['network']
    return np.column_stack([network(detuning_ghz,state)[0][:,0,0] for state in (True,False)])


def free_frequency(context, emitted):
    amplitude = context['network'](emitted)[0][:,0,0]
    return np.atleast_1d(emitted)-KLD*np.imag(amplitude*np.exp(-1j*np.arctan(ALPHA)))


def branch_data(context, free, emitted):
    matrix=context['matrix']*np.exp(2j*np.pi*emitted*context['local_delay_ns'])
    twin=np.zeros((8,8),complex)
    twin[:4,:4]=twin[4:,4:]=matrix
    paths=context['factors']*np.exp(2j*np.pi*emitted*context['delays'])
    m=np.zeros((8,8),complex)
    for (i,j),value in zip(((3,5),(1,7),(6,6)),paths,strict=True):
        m[i,j]=m[j,i]=value
    launch=np.zeros(8,complex)
    launch[0]=1.
    incoming=np.linalg.solve(np.eye(8)-m@twin,launch)
    outgoing=twin@incoming
    n=RATE*outgoing[0].real/GAIN
    current_delta=2.*np.pi*free/1.e13/(ELECTRON_CHARGE*ACTIVE_VOLUME)/INVERSION
    power=(PUMP+current_delta-n)/(PUMP*(1.+n))
    discrepancy=complex(1.,ALPHA)*GAIN*n-2j*np.pi*(free-emitted)-RATE*outgoing[0]
    if power<=0. or abs(discrepancy)>5.e-7:
        raise ValueError('The selected stationary branch is dark or not a solution')
    return {'emission_ghz':emitted,'free_ghz':free,'equilibrium_power':float(power),'carrier':float(n),
            'incident':incoming*np.sqrt(power),'outgoing':outgoing*np.sqrt(power)}


def initial(context,theory):
    result={}
    for direction,name in zip((1,-1),('increase','decrease'),strict=True):
        guess=float(theory['initial_branches'][name])
        free=-direction*EXTENT
        if not np.isfinite(guess) or not -5.*FSR<guess<5.*FSR:
            raise ValueError('Initial frequency outside the assessed resonance band')
        grid=np.linspace(guess-.04,guess+.04,321)
        values=free_frequency(context,grid)-free
        crossings=np.flatnonzero(values[:-1]*values[1:]<=0.)
        if not len(crossings):
            raise ValueError('No stationary detuning near the submitted starting state')
        solutions=[brentq(lambda x:float(free_frequency(context,x)[0]-free),grid[i],grid[i+1]) for i in crossings]
        emitted=min(solutions,key=lambda x:abs(x-guess))
        closest=np.argmin(abs(context['cold_center_ghz']-emitted))
        if abs(emitted-guess)>.003 or abs(emitted-context['cold_center_ghz'][closest])>context['cold_width_ghz'][closest]:
            raise ValueError('The initial guess must lie on a narrow passive resonance branch')
        result[name]=branch_data(context,free,emitted)
    return result


def noise_readout(context,states):
    result={}
    for name,state in states.items():
        out=state['emission_ghz']
        free=state['free_ghz']
        p=state['equilibrium_power']
        n=state['carrier']
        field=np.sqrt(p)
        base=(1.+1j*ALPHA)*GAIN*n-2j*np.pi*(free-out)
        coupling=(1.+1j*ALPHA)*GAIN*field
        average=-PUMP*(1.+n)*field
        s=2j*np.pi*NOISE_FREQUENCIES_HZ*1.e-9
        upper = frequency_readout(context,out+1j*s/(2.*np.pi))[:,0]
        lower = frequency_readout(context,out+1j*s.conj()/(2.*np.pi))[:,0].conj()
        m=np.zeros((len(s),3,3),complex)
        m[:,0,0]=s-base+RATE*upper
        m[:,1,1]=s-base.conjugate()+RATE*lower
        m[:,0,2],m[:,1,2]=-coupling,-coupling.conjugate()
        m[:,2,:2]=-average
        m[:,2,2]=s+1.+PUMP*p
        forcing=np.broadcast_to(np.array([-2j*np.pi*field,2j*np.pi*field,0.]),(len(s),3))
        response=np.linalg.solve(m,forcing[...,None])[...,0]
        output=-s*(response[:,0]-response[:,1])/(4j*np.pi*field)
        slope=float((free_frequency(context,out+.000002)[0]-free_frequency(context,out-.000002)[0])/.000004)
        result[name]={'noise_frequency_hz':NOISE_FREQUENCIES_HZ.tolist(),'noise_power_transfer':(abs(output)**2).tolist(),
                      'static_power_transfer':1./slope**2}
    return result


def trace_analysis(samples,context,state):
    t,free,emitted,power=samples[:,:4].T
    if (not np.isfinite(samples).all() or (power<0.).any() or not (np.diff(t)>0.).all()
            or t[0]>.002 or t[-1]<STOP_NS-.010 or np.max(np.diff(t))>.020):
        raise ValueError('Every trace must cover the declared protocol without nonphysical power')
    n=len(TIME_GRID)
    t_uniform=TIME_GRID[:n-(TIME_GRID[-1]>t[-1])]
    drive=np.interp(t_uniform,t,free)
    light=np.interp(t_uniform,t,power)
    luminescence=np.interp(t_uniform,t,emitted)
    forward=free[-1]>free[0]
    expected=(1 if forward else -1)*np.clip((t_uniform-START_NS)*SWEEP_RATE-EXTENT,-EXTENT,EXTENT)
    if np.max(abs(expected-drive))>.005:
        raise ValueError('The submitted current-induced detuning does not follow the prescribed ramp')
    smooth=uniform_filter1d(luminescence,41,mode='nearest')
    center=context['cold_center_ghz']
    width=context['cold_width_ghz']
    close=np.argmin(abs(smooth[:,None]-center),axis=1)
    usable=(t_uniform>=START_NS+5.)&(t_uniform<=START_NS+RAMP_NS-5.)
    good=usable & (light>.1) & (abs(smooth-center[close])<width[close])
    good &= abs(np.gradient(smooth,t_uniform))<.6*SWEEP_RATE
    intervals=np.flatnonzero(np.diff(np.r_[False,good,False])).reshape(-1,2)
    episodes=[]
    for a,b in intervals:
        if t_uniform[b-1]-t_uniform[a]<2.5:
            continue
        ids,count=np.unique(close[a:b],return_counts=True)
        j=int(ids[np.argmax(count)])
        episodes.append({'start_ns':float(t_uniform[a]),'end_ns':float(t_uniform[b-1]),
                         'start_free_ghz':float(drive[a]),'end_free_ghz':float(drive[b-1]),
                         'mode':j,'mean_power':float(np.mean(light[a:b])),'samples':int(b-a)})
    hold=(t_uniform>=20.)&(t_uniform<=40.)
    init=(state is None or (max(abs(luminescence[hold]-state['emission_ghz']))<.003
                            and max(abs(light[hold]-state['equilibrium_power']))<.015))
    return {'sustained_fraction':sum(e['samples'] for e in episodes)/int(np.count_nonzero(usable)),
            'verified_hold':bool(init),'episodes':episodes,'distinct_modes':sorted(set(e['mode'] for e in episodes)),
            'direction':'increase' if forward else 'decrease'}


def read_trace(path,context,state):
    with np.load(path,allow_pickle=False) as data:
        raw=data['values']
        if tuple(data['channels'].tolist())!=CHANNELS or raw.ndim!=2 or raw.shape[1]!=len(CHANNELS):
            raise ValueError('Trajectory channel order or shape does not match the protocol')
    return trace_analysis(raw,context,state)


def run_trusted(root,workdir,context,states,rate_source_dir):
    workdir=Path(workdir)
    rate_source_dir=Path(rate_source_dir)
    workdir.mkdir(parents=True,exist_ok=True)
    for filename in ('frozen_s_laser.cpp','prelocked_delayed_laser_r1.cpp','calibrated_laser_r2.cpp'):
        (workdir/filename).write_bytes((rate_source_dir/filename).read_bytes())
    mirror,matched=workdir/'mirror',workdir/'matched'
    for src,exe in (('prelocked_delayed_laser_r1.cpp',mirror),('calibrated_laser_r2.cpp',matched)):
        subprocess.run(['/usr/bin/g++','-std=c++17','-O3',str(workdir/src),'-o',str(exe)],check=True,timeout=55)
    optics=workdir/'optics.txt'
    optics.write_text(context['optics_text'],encoding='utf-8')

    def replay(label):
        direction='decrease' if 'decrease' in label else 'increase'
        sign='1' if direction=='increase' else '-1'
        step='.00005' if label.endswith('_fine') else '.00010'
        raw=workdir/f'{label}.bin'
        state=None if label.startswith('matched') else states[direction]
        if state is None:
            argv=[str(matched),str(optics),str(raw),sign,'0',step]
        else:
            warm=workdir/f'{label}.initial.txt'
            with warm.open('x',encoding='utf-8') as stream:
                print(repr(state['emission_ghz']),repr(state['carrier']),repr(np.sqrt(state['equilibrium_power'])),file=stream)
                for wave in (state['incident'],state['outgoing']):
                    for z in wave:
                        print(repr(float(z.real)),repr(float(z.imag)),file=stream)
            argv=[str(mirror),str(optics),str(warm),str(raw),sign,step]
        subprocess.run(argv,check=True,timeout=120)
        raw_array=np.fromfile(raw,dtype='<f8').reshape(-1,len(CHANNELS))
        data=workdir/f'{label}.npz'
        np.savez_compressed(data,channels=np.array(CHANNELS),values=raw_array)
        return label,trace_analysis(raw_array,context,state)

    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(pool.map(replay,CASES))
