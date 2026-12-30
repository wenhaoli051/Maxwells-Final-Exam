"""Array-only audit of a spherical electrowetting relay. No RayOptics dependency."""
import sys,json
from pathlib import Path
import numpy as np

radius=np.array([4.,4.,4.,5.,5.,5.,5.,5.,5.,4.,4.,4.])
lam=np.array([.4861,.5876,.6563])
weight=np.array([.25,.5,.25])
C=[1.52238,1.51680,1.51432]
F=[1.63208,1.62004,1.61503]
O=[1.5488,1.5410,1.5376]
W=[1.3418,1.3360,1.3334]
air=[1.,1.,1.]
def layout(x):
    f=x['front']
    if np.any(f<[29.6,37.8,67.,86.8]) or np.any(f>[31.2,51.,80.2,88.4]):
        raise ValueError('axial bay')
    z=(f[:,None]+np.array([[0.,t,6.] for t in (4.,3.,3.,2.)])).ravel()
    if not np.all(np.isin(x['flip'],[0,1])):raise ValueError('material order')
    layers=[air]
    for pair,rev in zip([(C,F),(O,W),(O,W),(C,F)],x['flip']):
        layers.extend(pair[::-1] if rev else pair)
        layers.append(air)
    return z,np.array(layers)
errors=.00008
ij=np.array([(i,j) for j in range(-8,9) for i in range(-8,9) if i*i+j*j<=64])
nr=len(ij)
axis=nr//2
pupil=np.column_stack([1.55*ij/8,np.full(nr,28.)])
index={tuple(p):i for i,p in enumerate(ij)}
shifts=[]
for orient in range(2):
    for step in range(1,9):
        delta=np.eye(2,dtype=int)[orient]*step
        pairs=[(i,index[tuple(p+delta)]) for i,p in enumerate(ij) if tuple(p+delta) in index]
        shifts.append(np.array(pairs).T)
disk=np.array([len(I)/nr for I,J in shifts])

# Performance limits require validation against a reference prescription.
limits=dict(worst_rms_mm=.022,weighted_rms_mm=.016,lateral_colour_mm=.012,
            corrected_max=.20,gain_peak=4.,gain_rms=2.4)
transfer_floor=.08

def read(folder):
    for name in ('answer.npz','run.py','report.md'):
        assert (folder/name).is_file() and (folder/name).stat().st_size
    shapes=dict(front=(4,),flip=(4,),glass=(6,),liquid=(2,7),filter=(16,6,5),hits=(5,4,3,nr,12,3),
                sensor=(5,4,3,nr,2),opd=(5,4,3,nr),otf=(5,4,3,16),corrected=(5,4,16))
    out={}
    with np.load(folder/'answer.npz',allow_pickle=False) as data:
        for name,shape in shapes.items():
            x=data[name]
            if name=='flip':
                assert x.shape==shape and x.dtype.kind in 'iu' and np.all(np.isin(x,[0,1]))
                out[name]=x.astype(int)
                continue
            expected='c' if name in ('filter','otf','corrected') else 'f'
            assert x.shape==shape and x.dtype.kind==expected
            assert np.isfinite(x).all() and np.max(abs(x))<1.e9
            out[name]=x.astype(complex if expected=='c' else float)
    return out

def curves(g,l):
    a=np.zeros((len(l),12))
    a[:,[0,1,2,9,10,11]]=g
    a[:,[4,7]]=l
    return a

def extrema(coeff):
    p=np.polynomial.Polynomial(coeff)
    roots=p.deriv().roots()
    t=roots.real[(abs(roots.imag)<1.e-6)&(abs(roots.real)<=1.)]
    values=p(np.r_[-1.,t,1.])
    return min(values),max(values)

def mechanical(g,l,metrics,zv):
    intervals=np.array([extrema(c) for c in l])
    metrics['peak_liquid']=float(abs(intervals).max())
    if abs(g).max()>.10+1.e-10 or abs(intervals).max()>.13+1.e-10:
        raise ValueError('curvature bounds')
    low,high=intervals[:,0]-errors,intervals[:,1]+errors
    lo,hi=curves(g,np.vstack([low,high]))
    # Spherical sag is increasing in curvature. For fixed curvatures the
    # derivative of a sag difference keeps its sign over the shared radius.
    r=np.minimum(radius[:-1],radius[1:])
    sag=lambda c:c*r*r/(1.+np.sqrt(1.-(c*r)**2))
    gaps=np.diff(zv)+np.minimum(0.,sag(lo[1:])-sag(hi[:-1]))
    material=np.array([True,True,False,True,True,False,True,True,False,True,True])
    metrics['material_min_mm']=float(gaps[material].min())
    metrics['clearance_min_mm']=float(gaps[~material].min())
    if min(gaps[material])<=.42 or min(gaps[~material])<=0.:
        raise ValueError('profile overlap or thin layer')

def inner(a,b):
    return np.einsum('...k,...k->...',a,b)

def trace(m,h,curves,keep,zv,media):
    # batch x wavelength x sampled pupil x xyz
    b=len(m)
    start=np.zeros((b,1,1,3))
    start[:,0,0,1]=h
    r=np.broadcast_to(pupil,(b,3,nr,3)).copy()
    d=r-start
    opl=np.sqrt(inner(d,d))
    d/=opl[...,None]
    hits=[]
    margin=np.inf
    for j,z in enumerate(zv):
        c=curves[:,j,None,None]
        r[...,2]-=z
        # Solve c |r+td|^2 = 2 (r_z + t d_z) on the vertex cap.
        B=d[...,2]-c*inner(r,d)
        K=c*inner(r,r)-2*r[...,2]
        disc=B*B-c*K
        if disc.min()<=0.:raise ValueError('surface missed')
        t=K/(B+np.sqrt(disc))
        if t.min()<=0.:raise ValueError('ray reverses')
        r+=t[...,None]*d
        margin=min(margin,radius[j]-np.sqrt(inner(r[...,:2],r[...,:2]).max()))
        if margin< -1.e-10:raise ValueError('vignetted')
        opl+=media[j][None,:,None]*t
        N=-c[...,None]*r
        N[...,2]+=1.
        if N[...,2].min()<=0.:raise ValueError('wrong spherical cap')
        r[...,2]+=z
        if keep:hits.append(r.copy())
        incidence=inner(d,N)
        if incidence.min()<=0.:raise ValueError('back-facing cap')
        e=(media[j]/media[j+1])[None,:,None,None]*(d-incidence[...,None]*N)
        rest=1.-inner(e,e)
        if rest.min()<=0.:raise ValueError('total internal reflection')
        d=e+np.sqrt(rest)[...,None]*N
        if d[...,2].min()<=0.:raise ValueError('non-forward ray')
    image=np.zeros_like(start)
    image[:,0,0,1]=-m*h
    image[...,2]=124.
    last=image-r
    opl+=np.sqrt(inner(last,last))
    opd=1000.*(opl-opl[:,:,axis,None])
    xy=r[...,:2]+(last[...,2]/d[...,2])[...,None]*d[...,:2]
    err=xy-image[...,:2]
    phase=np.exp((2j*np.pi/lam)[None,:,None]*opd)
    H=np.stack([np.sum(phase[:,:,J]*phase[:,:,I].conj(),axis=-1)/nr for I,J in shifts],axis=-1)
    public=dict(hits=np.stack(hits,axis=3),sensor=xy,opd=opd,otf=H) if keep else None
    return err,H,margin,public

def settings():
    visible=np.array([(m,h,0.,0.) for m in [.65,.875,1.1,1.325,1.55] for h in [0.,.31,.65,.92]])
    # Include corners of both independent drive errors, off-grid points,
    # field and zoom endpoints and single-drive changes.
    values=np.r_[-1.,0.,1.,np.cos((np.arange(29)+.5)*np.pi/29)]
    heights=np.r_[0.,.92,.92*(np.arange(9)+.31)/9]
    grid=np.array([(1.1+.45*t,h,i*errors,j*errors)
                   for t in values for h in heights for i,j in [(0,0),(1,-1),(-1,1),(1,1),(-1,-1)]])
    rng=np.random.default_rng(419113)
    blind=rng.uniform([.65,0.,-errors,-errors],[1.55,.92,errors,errors],(384,4))
    blind[:32,2]=0.
    blind[32:64,3]=0.
    return visible,np.vstack([grid,blind])

def contract(x,points,keep,failed):
    metrics={}
    zv,media=layout(x)
    def update(key,y,reduce=max):
        f=float(np.max(y) if reduce is max else np.min(y))
        if not np.isfinite(f):raise ValueError('non-finite trace')
        metrics[key]=reduce(f,metrics.get(key,f))
    for start in range(0,len(points),32):
        m,h,v1,v2=points[start:start+32].T
        t=(m-1.1)/.45
        liquid=np.polynomial.polynomial.polyval(t,x['liquid'].T).T+np.column_stack([v1,v2])
        curv=curves(x['glass'],liquid)
        err,H,margin,public=trace(m,h,curv,keep,zv,media)
        otf=np.einsum('bcj,c->bj',H,weight)
        gain=np.polynomial.polynomial.polyval2d(t,h/.92,x['filter'].transpose(1,2,0)).T
        restored=gain*otf
        if keep:
            public['corrected']=restored
            for key,tol in [('hits',1.e-5),('sensor',2.e-6),('opd',3.e-5),
                            ('otf',2.e-5),('corrected',2.e-4)]:
                submitted=x[key].reshape((-1,)+public[key].shape[1:])[start:start+len(m)]
                delta=abs(submitted-public[key])
                update('delta_'+key,delta)
                if delta.max()>tol:failed.append(key)
        e2=inner(err,err)
        centre=np.mean(err,axis=2)
        dc=centre[:,:,None,:]-centre[:,None,:,:]
        residual=abs(restored-disk)
        update('pupil_margin_mm',margin,min)
        update('worst_rms_mm',np.sqrt(e2.mean(2)))
        update('weighted_rms_mm',np.sqrt(e2.mean(2)@weight))
        update('ray_peak_mm',np.sqrt(e2))
        update('centroid_mm',np.sqrt(inner(centre,centre)))
        update('lateral_colour_mm',np.sqrt(inner(dc,dc)))
        update('mix_min',abs(otf),min)
        update('colour_min',abs(H),min)
        update('mix_relative_min',abs(otf)/disk,min)
        update('uncorrected_max',abs(otf-disk))
        update('corrected_max',residual)
        update('corrected_rms',np.sqrt(np.mean(residual**2,axis=1)))
        update('gain_peak',abs(gain))
        update('gain_rms',np.sqrt(np.mean(abs(gain)**2,axis=1)))
    return metrics

def audit(folder):
    failed=[];metrics={}
    x=read(folder)
    try:
        mechanical(x['glass'],x['liquid'],metrics,layout(x)[0])
        for label,points in zip(('public','hidden'),settings()):
            vals=contract(x,points,label=='public',failed)
            metrics[label]=vals
            for key,threshold in limits.items():
                if vals[key]>threshold:failed.append(label+' '+key)
            if vals['mix_min']<transfer_floor:failed.append(label+' mix_min')
    except ValueError as e:
        failed.append(str(e)[:100])
    return dict(score=int(not failed),metrics=metrics,failed=sorted(set(failed)))

if __name__=='__main__':
    try:
        with np.errstate(over='raise',divide='raise',invalid='raise'):
            out=audit(Path(sys.argv[1]))
    except Exception as e:out=dict(score=0,metrics={},failed=[type(e).__name__])
    print(json.dumps(out,allow_nan=False))
