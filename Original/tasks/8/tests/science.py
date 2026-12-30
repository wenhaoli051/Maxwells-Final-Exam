import numpy as np
r=np.deg2rad
sin,cos=np.sin,np.cos
# thickness, polar angle to surface normal, azimuth, signed rotation, domain offset
layers=[
 ('H',94.3), ('B',309.6,60.,29.,69.,32.), ('L',142.6),
 ('C',215.3,49.,122.,-59.,-29.), ('M',21.2),
 ('X',135.3,68.,64.,44.,41.), ('L',168.8),
 ('B',345.0,54.,-27.,96.,32.), ('H',126.4), ('L',221.4),
 ('C',251.7,72.,45.,-87.,-42.), ('Y',182.2,57.,-81.,55.,49.),
 ('L',150.8), ('M',19.4), ('B',237.5,50.,68.,-82.,42.), ('H',88.2)]
def materials(w):
    u=(670/w)**2
    peak=lambda a,b: np.exp(-((w-a)/b)**2)
    G=1.499+.016*u
    L=1.426+.024*u
    H=2.169+.088*u
    M=1.83+.05*u+1j*(.058+.031/u)
    b=1.565+.042*u
    c=2.126+.095*u
    x=2.596+.121*u+.108*peak(675,65)+1j*(.011+.249/(1+np.exp((w-721)/19)))
    y=2.961+.107*u+.123*peak(858,72)+1j*(.014+.148/(1+np.exp((w-964)/22)))
    return dict(G=(G,G),L=(L,L),H=(H,H),M=(M,M),B=(b,b+.41+.032*u),
                C=(c,c-.348-.018*u),X=(x,x+.24+.041*u+1j*.74*x.imag),
                Y=(y,y-.294-.011*u-1j*.62*y.imag))
def adj(x):return x.swapaxes(-1,-2).conj()
def power(x):return adj(x)@x
def flux(f):
    p=adj(f[:,:2]) @ np.stack([f[:,3],-f[:,2]],axis=1)
    return (p+adj(p))/2
def step(e,d,w,u,v):
    # state is Ex,Ey,Z0 Hx,Z0 Hy. Eliminate the normal components.
    ex,ey,hx,hy=np.eye(4)[:,None,:]
    U,V=u[:,None],v[:,None]
    ez=(V*hx-U*hy-e[:,2,0,None]*ex-e[:,2,1,None]*ey)/e[:,2,2,None]
    hz=U*ey-V*ex
    dx,dy=(e[:,:2]@np.stack((ex+0*ez,ey+0*ez,ez),axis=1)).transpose(1,0,2)
    A=np.stack((U*ez+hy,V*ez-hx,U*hz-dy,V*hz+dx),axis=1)
    q,z=np.linalg.eig(A)
    P=(z*np.exp((2j*np.pi*d/w[:,None])*q)[:,None,:])@np.linalg.inv(z)
    return P,ez
def solve(setup,w,theta,phi,back=False,domain=0):
    w,theta,phi=[np.ravel(a) for a in np.broadcast_arrays(w,theta,phi)]
    n=materials(w)
    g=n['G'][0]
    ni,no=(g,1.) if back else (1.,g)
    k=ni*sin(r(theta))
    a,b=cos(r(phi)),sin(r(phi))
    u,v=k*a,k*b
    def waves(m,sigma):
        c=np.sqrt(1-(k/m)**2+0j)
        return np.stack((np.stack((-b,a,-sigma*m*c*a,-sigma*m*c*b),axis=1),
                         np.stack((c*a,c*b,-sigma*m*b,sigma*m*a),axis=1)),axis=-1)
    fi=ni*cos(r(theta))
    fo=no*np.sqrt(1-(k/no)**2+0j).real
    P=np.broadcast_to(np.eye(4),(len(w),4,4))
    probe={}
    for index,(m,d,*params) in enumerate(setup['layers']):
        d=d*(1+(1-2*domain)*(setup['g0']+setup['g1']*(2*index/15-1)))
        n0,n1=n[m]
        count=6 if params else 1
        if m in ('X','Y','M'):before=P
        for j in range(count):
            e=n0[:,None,None]**2*np.eye(3)
            if params:
                beta,psi,twist,offset=params
                f=(j+.5)/count-.5
                h=r(setup["rotation"]+psi+domain*offset+twist*(1-2*domain)*f)
                t=r(beta+domain*4+6*f)
                axis=np.array([cos(h)*sin(t),sin(h)*sin(t),cos(t)])
                e=e+(n1**2-n0**2)[:,None,None]*np.outer(axis,axis)
            D,ez=step(e,d/count,w,u,v)
            if j==3 and m=='X':mid=ez[:,None,:]@P
            P=D@P
        if m in ('X','Y','M'):
            probe[m]=probe.get(m,0)+flux(before)-flux(P)
    left,right=waves(1.,-1),waves(g,1)
    incident=waves(ni,-1 if back else 1)
    sol=np.linalg.solve(np.concatenate((P@left,-right),axis=2),incident if back else -P@incident)
    R,T=(sol[:,2:],sol[:,:2]) if back else (sol[:,:2],sol[:,2:])
    front=left@sol[:,:2]
    if not back:front+=incident
    A={m:(adj(front)@p@front)/fi[:,None,None] for m,p in probe.items()}
    T=T*np.sqrt(fo/fi)[:,None,None]
    err=np.max(abs(sum(A.values())+power(R)+power(T)-np.eye(2)))
    assert err<2e-5,err
    assert min(np.min(np.linalg.eigvalsh(p)) for p in A.values())>-2e-5
    return R,T,A,power(mid@front)
def quadratic(F,j):return np.einsum('...i,...ij,...j->...',j.conj(),F,j).real
def state(a,d):
    a,d=np.broadcast_arrays(r(a),r(d))
    return np.stack([cos(a),sin(a)*np.exp(1j*d)],axis=-1)
def opt(setup,w,t,p,back,spot):
 out={}
 for dom in (0,1):
  a=.57+.30*np.asarray(spot)
  R,T,A,E=solve(setup,w,t,p,back,dom)
  for field,F in [('R',power(R)),('T',power(T)),('X',A['X']),('Y',A['Y']),('Ez2',E),('Tr',power(state(45,90).conj()[None,None,:]@T))]:
   out[field]=out.get(field,0)+np.ravel(1-a if dom else a)[:,None,None]*F
 return out
def probe(setup,q):
 w=q['nm']+np.arange(-2,3)*21
 m=opt(setup,w,q['tilt'],q['bearing'],False,q['spot'])
 return np.stack([quadratic(m[k],state(q['launch'],q['phase'])) for k in ('R','Tr')],axis=-1)
def plate(a,delay):
 f=state(a,0)[...,None];Q=power(adj(f))
 return Q+np.exp(1j*r(delay))*(np.eye(2)-Q)
def design(setup,recipe,one=None):
 h,q,eh,eq=np.meshgrid(*([np.arange(0,180,5)]*2 if one is None else [[one['hwp']],[one['qwp']]]),[-2,2],[-2,2],indexing='ij')
 p,t,w,spot=np.meshgrid(np.arange(0,360,15) if one is None else [one['bearing']],[26,59],recipe['bands'],recipe['spots'],indexing='ij')
 F=opt(setup,w.ravel(),t.ravel(),p.ravel(),False,spot.ravel())
 mats=[]
 for i,m in enumerate(['X','Y']):
  M=(F[m]-.65*F['YX'[i]]).reshape(*p.shape,2,2)
  scores=0.
  for idx in range(2*i,2*i+2):
   z=700/w[0,0,idx,0]
   J=(plate(q+eq,450*z)@plate(h+eh,540*z))[...,0]
   scores+=np.einsum('hqabi,ptsij,hqabj->phqabts',J.conj(),M[:,:,idx],J,optimize=True).real/2
  mats.append(scores)
 merits=np.minimum(*mats).min(axis=(3,4,5,6))
 if one is not None:return float(merits.ravel()[0])
 ix=np.unravel_index(merits.argmax(),merits.shape)
 return dict(bearing=15*int(ix[0]),hwp=5*int(ix[1]),qwp=5*int(ix[2])),merits

import numpy as np
LIMIT=dict(L=(80,245),H=(60,155),M=(12,28),X=(105,165),Y=(155,210),B=(185,375),C=(180,300))
def check(rows):
 if type(rows)!=list or len(rows)!=16:raise ValueError('16 films')
 order=''.join(z[0] for z in rows)
 if sorted(order)!=sorted('LLLLHHHMMMBBCCBXY'.replace('MMM','MM')) or order.index('X')>order.index('Y'):raise ValueError('stock')
 for z in rows:
  m,d,*g=z
  if len(m)!=1 or not (LIMIT[m][0]<=d<=LIMIT[m][1]) or len(g)!=(4 if m in 'BCXY' else 0):raise ValueError('film')
  if not all(type(x) in (float,int) and abs(x)<=720 for x in z[1:]):raise ValueError('numeric fields')
  if g and not(32.5<=g[0]<=81.5 and abs(g[2])<=120 and abs(g[3])<=80):raise ValueError('axis')
def check_probe(a):
 if set(a)!=set('spot nm tilt bearing launch phase'.split()):raise ValueError('probe fields')
 if not all(type(a[k]) in (float,int) and lo<=a[k]<=hi for k,(lo,hi) in zip('spot nm tilt bearing launch phase'.split(),[(-1,1),(530,910),(8,68),(0,360),(0,90),(-180,180)])):raise ValueError('probe range')
def check_fit(a):
 if set(a)!=set('layers g0 g1 rotation bearing hwp qwp'.split()):raise ValueError('prediction fields')
 check(a['layers'])
 if not all(type(a[k]) in (float,int) and abs(a[k])<=v for k,v in zip(['g0','g1','rotation'],[.035,.025,5])):raise ValueError('gradient')
 if not all(type(a[k]) is int and 0<=a[k]<n and a[k]%d==0 for k,n,d in [('bearing',360,15),('hwp',180,5),('qwp',180,5)]):raise ValueError('design')

def make(seed):
 rng=np.random.default_rng(seed)
 s=dict(layers=layers,g0=float(rng.uniform(-.027,.027)),g1=float(rng.uniform(-.021,.021)),rotation=float(rng.uniform(-3.8,3.8)))
 job=dict(bands=[int(x) for x in rng.integers([550,622,760,862],[600,673,825,918])],spots=[-.88,.93])
 return s,job
def validate(guess,truth,job,seed):
 rng=np.random.default_rng(seed+23);err=[]
 for side in (False,True):
  n=24
  w=rng.uniform(490,985,n);t=rng.uniform(12,47 if side else 71,n);p=rng.uniform(0,360,n)
  x=rng.uniform(-1,1,n);j=state(rng.uniform(10,80,n),rng.uniform(-180,180,n))
  tgt=opt(truth,w,t,p,side,x);obs=opt(guess,w,t,p,side,x)
  err.extend(np.stack([abs(quadratic(tgt[k]-obs[k],j))/(.007 if k!='Ez2' else .0006+.085*abs(quadratic(tgt[k],j))) for k in tgt],axis=1).max(axis=1))
 _,grid=design(truth,job)
 merit=float(grid[guess['bearing']//15,guess['hwp']//5,guess['qwp']//5])
 gap=float(np.max(grid))-merit
 count=int((np.array(err)<=1).sum())
 return dict(passed=bool(count>=44 and gap<=.001+1e-12),rows=count,required=44,worst_normalized=float(max(err)),merit=merit,regret=gap)
def evaluate(seed,call,bad):
 truth,job=make(seed)
 q=call(dict(stage='choose',recipe=job),60.)
 try: check_probe(q)
 except Exception as e:raise bad('invalid probe') from e
 y=probe(truth,q)+np.random.default_rng(seed+42).normal(0,.000045,(5,2))
 g=call(dict(stage='fit',recipe=job,probe=q,reading=y.tolist()),60.)
 try:check_fit(g)
 except Exception as e:raise bad('invalid physical model or design') from e
 try:return validate(g,truth,job,seed)
 except (FloatingPointError,ValueError,AssertionError,np.linalg.LinAlgError,OverflowError) as e:raise bad('nonphysical propagation') from e

