"""Synthetic coded SHG microscope and pulsed thermal acceptance bench."""
import os
for var in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[var]='1'
import numpy as np

N=64
PUMP=np.array([.58,.81,1.])
LO=.35
NC=370
TIMES=[-2,2,4,11]

def chip(seed):
    rng=np.random.default_rng(seed)
    z=(np.arange(N)+.5)/N
    # Integrate the local phase mismatch up to each thin nonlinear section.
    def integral(a):
        return (np.cumsum(a)-.5*a)/N
    alpha=rng.uniform(13.,16.)*rng.uniform(.81,1.19,N)
    slopes=rng.uniform(20.,27.)*rng.uniform(.78,1.22,N)
    beta=rng.choice([-1.,1.])*rng.uniform(6.2,9.4)*rng.uniform(.8,1.2,N)
    responses=np.array([integral(v) for v in [slopes,beta,alpha,alpha*(2*z-1)]])
    phase=rng.uniform(-np.pi,np.pi,N) + rng.uniform(-np.pi,np.pi)
    w=rng.uniform(.73,1.23,N)
    cold=w/w.sum()*np.exp(1j*phase)
    R=np.array([[rng.uniform(.52,.66),rng.uniform(.015,.088)],
                [rng.uniform(.018,.077),rng.uniform(.43,.6)]])
    # A positive mean rise and a signed axial gradient from the two heat sources.
    K=np.array([[rng.uniform(.25,.38),rng.uniform(.50,.77),rng.uniform(1.15,1.55)],
                [rng.uniform(-.15,.01),rng.uniform(.35,.67),rng.uniform(-1.12,-.65)]])
    H=(np.eye(2)-R)@K
    V=np.diag(rng.uniform(.65,1.35,2))@np.array([[1.,rng.uniform(-.98,-.62)],[1.,rng.uniform(.52,.99)]])
    responses=(responses-responses[:,:1])*rng.choice([-1,1])
    # Linear phase advance of the cold fixture's short optical packets.
    ramp=rng.uniform([-.11,-.135],[.11,.135])
    return dict(phase_link=np.random.default_rng(seed+270212).uniform([-3.,-1.4,-.9],[3.,1.4,.9]),ramp=ramp,tap=int(rng.integers(23,43)),g=rng,cold=cold,B=responses,R=R,H=H,V=V,offset=rng.uniform(-.28,.28,2),x=float(rng.uniform(.61,.875)))

def fields(c,x,t,g):
    q=np.stack(np.broadcast_arrays(x,x*x,t,g),axis=-1)
    return c['cold']*np.exp(1j*(q@c['B']))

def survey(c):
    return dict(stage='survey',x0=c['x'],levels=PUMP.tolist(),lo=LO,steps=18,readout=TIMES)

def charge(codes):
    # Floating row and column buses in the cold characterization fixture.
    v=np.asarray(codes,dtype=int)
    m=np.zeros((len(v),8,8),int)
    i,j=np.divmod(np.arange(N),8)
    m[:,(i+2*j)%8,(i+3*j)%8]=v
    return np.c_[m.sum(axis=1),m.sum(axis=2)]

def scans(c,u,plan):
    rng=c['g']
    modes=np.array(plan['states'],float)
    ramp=c['ramp'][0]+c['ramp'][1]*modes[:,0]
    a=fields(c,*modes.T)*np.exp(1j*ramp[:,None]*np.arange(N))
    # Field impulse response, then coherent sum in each time bin.
    v=a[:,None,:]*np.asarray(plan['codes'])[None,:,:]
    bins=np.zeros((len(modes),NC,N+5),complex)
    for k in range(6):bins[:,:,k:k+N]+=v/np.sqrt(6.)
    I=(np.abs(bins)**2).sum(-1)
    # Average over fast independent phase pickup. Integer bus currents
    # remove every nonzero Fourier order of the random piston gradient.
    wandering=np.any(charge(plan['codes'])!=0,axis=1)
    I[:,wandering]=np.sum(abs(a)**2,axis=1)[:,None]
    I+=rng.normal(0,3e-7,(5,NC))
    volts=modes[:,1:]@c['V'].T+c['offset']+rng.normal(0,1e-6,(5,2))
    return dict(u,stage='pulses',**plan,powers=I.tolist(),volts=volts.tolist())

def train(c,patterns,x,p,b):
    n=len(p)
    state=np.zeros((n,2))
    trace=[]
    for j in range(18):
        temp=b[:,min(j,11)]+state[:,0]
        emitted=fields(c,x,temp,state[:,1])*patterns
        power=np.abs(emitted.sum(axis=-1))**2
        middle=np.abs(emitted[:,:c['tap']].sum(axis=-1))**2
        trace.append(np.c_[state,power,emitted.sum(axis=-1).real,emitted.sum(axis=-1).imag])
        state=state@c['R'].T+np.c_[p,p*p*power,p*p*middle]@c['H'].T
    return np.stack(trace,axis=1)

def link(c,x):
    # Unwrapped phase in radians. The temporary reference fibre has
    # unknown group delay and dispersion. Carrier lock fixes only x=0.
    return 2*np.pi*np.column_stack((x,x**2,x**3))@c['phase_link']

def thermal(c,v,trial):
    x,p,b=np.array(trial['runs'],float).T
    y=train(c,np.asarray(trial['patterns']),x,p,np.tile(b[:,None],(1,12)))
    a=y[:,:,3]+1j*y[:,:,4]
    mix=np.abs(a+LO*np.exp(1j*(np.array(trial['phase'])+link(c,x)[:,None])))**2
    y=np.concatenate((y[:,:,:3],mix[:,:,None]),axis=2)
    y[:,:,0]+=b[:,None]
    y[:,:,:2]=y[:,:,:2]@c['V'].T+c['offset']
    y+=c['g'].normal(0,1e-6,y.shape)
    return dict(v,stage='write',**trial,trace=y.tolist())

def dispatch(c,m,recipe):
    order=np.repeat(np.arange(3),4)
    x=c['x']+c['g'].uniform(-.012,.012,len(order))
    p=PUMP[order]*c['g'].uniform(.98,1.02,len(order))
    gap=c['g'].integers(24,37,len(order))
    return dict(m,stage='watch',**recipe,loads=[[int(i),float(a),float(b),int(j)] for i,a,b,j in zip(order,x,p,gap)])

def factory(c,recipe,loads):
    i,x,p,gap=np.asarray(loads).T
    i=i.astype(int)
    state=np.zeros((len(i),2))
    mask=np.asarray(recipe['pattern'])
    warm=np.asarray(recipe['bath'])[i]
    restart=np.asarray(recipe['restart'])[i]
    trace=[]
    for n in range(64):
        age=n-gap.astype(int)
        b=warm[:,min(11,n)].copy()
        on=(age>=2)&(age<8)
        b[on]=restart[on,age[on]-2]
        power=np.where((age==0)|(age==1),0.,p)
        emitted=fields(c,x,b+state[:,0],state[:,1])*mask
        net=emitted.sum(axis=1)
        eta=abs(net)**2
        tip=abs(emitted[:,:c['tap']].sum(axis=1))**2
        edge=abs(state[:,0]+b)+abs(state[:,1])
        trace.append(np.c_[eta,net.real,net.imag,edge,state])
        state=state@c['R'].T+np.c_[power,power**2*eta,power**2*tip]@c['H'].T
    return np.stack(trace,axis=1)
def grade(c,recipe,loads,pred,mux):
    profiles=[]
    g=c['g']
    for i,p in enumerate(PUMP):
        for j in range(15):
            offset,r=([(-.012,.98),(-.012,1.02),(.012,.98),(.012,1.02),(0.,1.)][j]
                      if j<5 else (g.uniform(-.012,.012),g.uniform(.98,1.02)))
            profiles.append([i,c['x']+offset,p*r,int(g.integers(24,37))])
    a=factory(c,recipe,profiles)
    gap=np.array(profiles)[:,3,None]
    t=np.arange(64)
    active=(t>=12)&((t<gap)|(t>=gap+2))
    eta=a[:,:,0]
    hi=np.where(active,eta,-1).max(1)
    lo=np.where(active,eta,2).min(1)
    coherent=float(a[:,:,1][active].min())
    worst=float(lo.min())
    ripple=float((hi-lo).max())
    edge=float(a[:,:,3].max())
    drift=float(np.ptp(a[:,-6:,4:],axis=1).max())
    restart=float(eta[np.arange(len(gap)),gap[:,0].astype(int)+2].min())
    response=factory(c,recipe,loads)
    ii=np.arange(12)[:,None]
    jj=np.array(loads)[:,3,None].astype(int)+TIMES
    actual=response[ii,jj]
    err=float(np.max(abs(actual[:,:,0]-np.asarray(pred))))
    bright=np.abs(actual[:,:,1]+1j*actual[:,:,2]+LO*np.exp(.5j*np.pi*np.arange(4)))**2
    bias=float(np.max(abs(bright-np.asarray(mux))))
    return dict(minimum_in_phase=coherent,interference_error=bias,passed=bool(coherent>=.48 and bias<=.015 and worst>=.31 and ripple<=.04 and edge<=1.35 and err<=.015 and drift<=.002),
                minimum_efficiency=worst,peak_ripple=ripple,hottest_edge=edge,watch_error=err,thermal_drift=drift,
                restart_floor=restart,efficient_profiles=int((lo>=.31).sum()),profile_floor=lo.tolist(),profile_peak=hi.tolist())
def table(z,key,dims,a,b,bad,binary=False):
    def valid(v,shape):
        if not shape:
            return type(v) in (int,float) and a<=v<=b and (not binary or v in (-1,1))
        return type(v)==list and len(v)==shape[0] and all(valid(y,shape[1:]) for y in v)
    data=z.get(key) if type(z)==dict else None
    if not valid(data,dims):raise bad('bad shape, type or value for '+key)
    return data

def evaluate(seed,call,bad):
    c=chip(seed)
    stage='survey'
    try:
        u=survey(c)
        a=call(u,60.)
        plan=dict(states=table(a,'states',(5,3),-1,1,bad),codes=table(a,'codes',(NC,64),-1,1,bad,True))
        if any(abs(r[0])>.45 for r in plan['states']):raise bad('spectrometer range')
        stage='pulses'
        v=scans(c,u,plan)
        b=call(v,60.)
        runs=table(b,'runs',(2,3),-1,1,bad)
        if any(abs(r[0])>.45 or r[1]<.35 or abs(r[2])>.75 for r in runs):raise bad('pulse limits')
        trial=dict(runs=runs,phase=table(b,'phase',(2,18),-3.15,3.15,bad),patterns=table(b,'patterns',(2,64),-1,1,bad,True))
        stage='write'
        m=thermal(c,v,trial)
        d=call(m,60.)
        bath=table(d,'bath',(3,12),-1,1,bad)
        if np.max(abs(np.diff(bath,axis=1)))>.48:raise bad('bath slew')
        restart=table(d,'restart',(3,6),-1,1,bad)
        if np.max(abs(np.diff(np.c_[np.asarray(bath)[:,-1],restart,np.asarray(bath)[:,-1]],axis=1)))>.48:raise bad('recovery slew')
        recipe=dict(bath=bath,restart=restart,pattern=table(d,'pattern',(64,),-1,1,bad,True))
        stage='watch'
        w=dispatch(c,m,recipe)
        r=call(w,60.)
        mux=table(r,'bright',(12,4),0,1.8225,bad)
        pred=table(r,'eta',(12,4),0,1,bad)
    except bad as exc:
        return dict(passed=False,stage=stage,reason=str(exc)[:150])
    return grade(c,recipe,w['loads'],pred,mux)
