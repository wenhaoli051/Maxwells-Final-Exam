"""Synthetic Doppler survey. Stellar shifts are first moments of the full continuous line."""
import numpy as np
from scipy.special import ndtr

YEAR=365.25
PX=np.arange(-10.,11.)
V=650.
INITIAL=np.linspace(-30,30,7)
CHECK=np.linspace(-29.5,29.5,81)
FUTURE=np.linspace(5*YEAR,8*YEAR,81)
MASS=np.array([.40,.23,.37])
FACTORS=np.array([.40,.78,1.27,1.27,.78,.40])
LEVELS=np.arange(-2.5,3.,1.)

def system(seed):
    # Consecutive IDs allow controlled same-star tests with and without a reflex signal.
    g=np.random.default_rng(seed//2)
    u=g.uniform
    n=12
    c=dict(key=seed//2,signal=bool(seed%2),period=u(251,466),amp=u(.83,1.60),ecc=u(.20,.47),mean0=u(-np.pi,np.pi),phi=u(-np.pi,np.pi),
           cycle=u(278,427),mag=u(.68,1.29),lag=u(-np.pi,np.pi),
           rot=u(20,39),spot=u(-np.pi,np.pi),harm=u(-np.pi,np.pi),cross=u(.38,.64),
           offsets=u(-2,2,n),trend=u(-.10,.10),alpha=u(1.5,4.5,n),colour=u(.045,.12,n),
           line=u(.34,.70,n),width=u(1.49,1.87,n),broad=u(-.012,.013,n),
           asym=u(.0018,.0042,n),base=u(-.002,.002,n),shape=u(.70,1.36,n),
           slope=u(-.9,.9,n),sag=u(-.6,.6,n),strength=u(3.2,8.9,n),
           loc=u(-16,16)+u(-.62,.62,n),scale=u(.58,1.06),
           annual=u(0,2*np.pi),drift0=u(-np.pi,np.pi))
    c.update(t=np.sort(np.concatenate([YEAR*j+u(-15,15,5) for j in range(3)])),
             d=u(-2.6,2.6,15),weather=int(g.integers(12)))
    c.update(air_tau=u(.037,.125,n), air_z=u(-1.8,1.8,n),
             air_sigma=u(.88,1.13,n), season=u(-np.pi,np.pi))
    c.update(ratio=u([.337,.955,2.37],[.397,1.045,2.71]),
             thermal=u(.94,1.06,(2,3))*[.063,.225,.080],
             phase2=u(-np.pi,np.pi),strength_table=u(.86,1.14,(2,6)))
    return c

def velocity(t,P,e,M0,ab):
    M=2*np.pi*t/P+M0
    # Monotone inversion with fixed brackets, independent of solver's Newton iteration.
    lo=M-e
    hi=M+e
    for _ in range(53):
        E=(lo+hi)*.5
        small=E-e*np.sin(E)<M
        lo=np.where(small,E,lo)
        hi=np.where(small,hi,E)
    nu=np.arctan2(np.sqrt(1-e**2)*np.sin(E),np.cos(E)-e)
    return ab[0]*(np.cos(nu)+e)+ab[1]*np.sin(nu)

def orbit(c,t):
    ab=c['amp']*np.array([np.cos(c['phi']),np.sin(c['phi'])])
    return velocity(t,c['period'],c['ecc'],c['mean0'],ab)

def detector(c,x):
    x=np.asarray(x)[:,None]
    return c['strength']*ndtr((x-c['loc'])/c['scale'])+c['slope']*(x/30)+c['sag']*(x/30)**2

def lamp(c,x,k):
    g=np.random.default_rng(c['key']+k*190013)
    z=detector(c,x)[...,None]/V
    return np.exp(-.5*((PX-z)/1.33)**2)+g.normal(0,3.e-5,(*z.shape[:2],len(PX)))

def state(c,t,d,k):
    g=np.random.default_rng(c['key']+k*270071)
    y=2*np.pi*t/YEAR
    x=26*np.sin(y+c['annual'])+d
    drift=3.5*np.sin(y+c['drift0'])+g.normal(0,1.35,len(x))
    r=2*np.pi*t/c['rot']+c['spot']
    a=.5*np.sin(r)+.14*np.cos(2*r)+.25*np.sin(y+c['spot'])+g.uniform(-.1,.1,len(x))
    s=1.08*np.cos(r)+.37*np.sin(2*r+c['harm'])+g.uniform(-.30,.30,len(x))
    s+=c['mag']*np.cos(2*np.pi*t/c['cycle']+c['lag'])
    # Two multiplets and three temperature populations, identical mass
    # weights and velocity fields in both. Depths follow excitation.
    h=2*np.pi*t/c['cycle']+c['phase2']
    shear=np.sin(r+.61)+.32*np.cos(h)+g.uniform(-.28,.28,len(t))
    pop=np.stack([a,shear,np.cos(h)+.42*np.sin(2*r)],1)
    change=np.array([[.14,-.08,.025],[.025,.12,.12],[-.115,.04,-.105]])
    temp=c['thermal']*(1+.45*np.tanh(4.2*np.einsum('ti,gki->tgk',pop,np.stack([change,-change[::-1]]))))
    pieces=(temp[:,:,None,:]*c['ratio']**LEVELS[:,None]*FACTORS[:,None]*c['strength_table'][:,:,None]).reshape(len(t),12,3)
    depth=pieces.sum(-1)
    w=pieces/depth[...,None]
    # Mass-weighted perturbation vanishes even when disk-integrated
    # apparent RV is exactly the same in two opposite orbital scenarios.
    f=w.mean(axis=1)
    f1=np.array([0.,1.,0.])-MASS[1]
    f2=np.array([1.,0.,0.])-MASS[0]
    target=s*.82+.63*np.sin(h+.8)+.44*np.sin(3*r+c['harm'])+(not c['signal'])*orbit(c,t)
    q=5.3*shear+3.1*np.cos(2*np.pi*t/c['cycle']+c['lag'])
    v=np.outer(q,f2)+np.outer((target-q*(f@f2))/(f@f1),f1)
    core=c['signal']*orbit(c,t)+c['trend']*(t/YEAR-2)+drift
    mu=core[:,None]+detector(c,x)+c['offsets']+np.einsum('tjk,tk->tj',w,v)
    width=c['width']*(1+np.outer(a,c['broad']))
    wing=c['base']+np.outer(s,c['asym'])
    return x,drift,a,s,mu,depth,width,wing,g,w,v

def absorption(z,shape,wing):
    # An odd, bounded distortion that changes neither the area nor its first moment.
    odd=z*((1+shape)*z*z-3.)*np.exp(-.5*shape*z*z)
    return np.exp(-.5*z*z)*(1+wing*odd)

def observe(c,t,d,k):
    x,drift,_,_,mu,depth,width,wing,g,_,_=state(c,t,d,k)
    z=(PX-mu[...,None]/V)/width[...,None]
    star=1.-depth[...,None]*absorption(z,c['shape'][:,None],wing[...,None])
    # One station-frame atmospheric line per window. Telescope micromotion
    # and the calibrated wavelength solution affect both frames separately.
    y=2*np.pi*t/YEAR
    wind=g.uniform(-.085,.085,len(t))
    column=1.+.23*np.cos(y+c['season'])+g.uniform(-.25,.25,len(t))
    air_center=(-5.6*np.sin(y+c['annual'])+wind+drift/V)[:,None]+c['air_z']+detector(c,x)/V
    tau=np.outer(column,c['air_tau'])[...,None]
    dist=(PX-air_center[...,None])/c['air_sigma'][:,None]
    star*=np.exp(-tau*np.exp(-.5*dist*dist))
    star+=g.normal(0,3.e-5,z.shape)
    ref=np.exp(-.5*((PX-drift[:,None]/V)/1.4)**2)+g.normal(0,4.e-5,(len(t),len(PX)))
    return dict(times=t,track=x,dither=d,science=star,monitor=ref)

def packet(c,stage,req=None,plan=None):
    data=dict(pixels=PX,cal_x=INITIAL,comb=lamp(c,INITIAL,1),check_x=CHECK,forecast_t=FUTURE)
    data.update(observe(c,c['t'],c['d'],1))
    if stage>=2:
        x=np.asarray(req['x'],float)
        data.update(cal_x=np.r_[INITIAL,x],comb=np.vstack([data['comb'],lamp(c,x,2)]))
    if stage>=3:
        keep=[np.delete(np.asarray(plan[k],float),c['weather']) for k in ('times','dither')]
        for k,y in observe(c,*keep,3).items():data[k]=np.concatenate([data[k],y])
    return dict(stage=stage,phase=float(c['annual']),scale=V,**{k:y.tolist() for k,y in data.items()})

def numbers(reply,key,shape,bad):
    def ok(x,dims):
        if not dims:return type(x) in (int,float) and -1.e8<x<1.e8
        return type(x) is list and len(x)==dims[0] and all(ok(v,dims[1:]) for v in x)
    a=reply.get(key) if type(reply) is dict else None
    if not ok(a,shape):raise bad('invalid '+key)
    return np.array(a,float)

def validate(stage,r,bad):
    if stage==1:
        x=numbers(r,'x',(6,),bad)
        if np.max(abs(x))>30 or np.min(np.diff(np.sort(x)))<.5:raise bad('comb range or spacing')
    elif stage==2:
        t=numbers(r,'times',(12,),bad)
        d=numbers(r,'dither',(12,),bad)
        numbers(r,'correction',(81,12),bad)
        if np.max(abs(d))>3 or np.min(np.diff(t))<2 or np.max(abs(t-np.repeat([3.,4.],6)*YEAR))>110:
            raise bad('campaign window, spacing or dither')
    else:
        ab=numbers(r,'ab',(2,),bad)
        p=float(numbers(r,'period',(),bad))
        e=float(numbers(r,'ecc',(),bad))
        angle=float(numbers(r,'mean0',(),bad))
        if type(r.get('signal')) is not bool:raise bad('signal must be boolean')
        if r['signal']:
            if not (245<=p<=475 and 0<=e<=.55 and .4<=np.linalg.norm(ab)<=2.):raise bad('invalid elements')
        elif p!=0 or np.any(ab) or e!=0 or angle!=0:raise bad('invalid null')

def metrics(c,plan,out):
    rms=lambda a:float(np.mean(np.square(a))**.5)
    calibration=rms(np.asarray(plan['correction'])-detector(c,CHECK))
    detected=out['signal']
    correct=detected==c['signal']
    period=float(abs(out['period']/c['period']-1)) if c['signal'] else None
    v=np.zeros_like(FUTURE)
    if detected:
        v=velocity(FUTURE,out['period'],out['ecc'],out['mean0'],out['ab'])
    forecast=rms(v-c['signal']*orbit(c,FUTURE))
    ecc=float(abs(out["ecc"]-c["ecc"])) if c["signal"] else None
    passed=bool(correct and (ecc is None or ecc<=.10) and calibration<=.17 and (period is None or period<=.018) and forecast<=.18)
    return dict(passed=passed,signal=c['signal'],detected=detected,period_relative=period,ecc_error=ecc,
                calibration=calibration,forecast=forecast,lost_index=int(c['weather']))

def evaluate(seed,call,bad):
    c=system(seed)
    req=plan=None
    for stage in (1,2,3):
        try:
            reply=call(packet(c,stage,req,plan),60.)
            validate(stage,reply,bad)
        except bad as exc:
            return dict(passed=False,stage=stage,reason=str(exc)[:160])
        if stage==1:req=reply
        if stage==2:plan=reply
    return metrics(c,plan,reply)
