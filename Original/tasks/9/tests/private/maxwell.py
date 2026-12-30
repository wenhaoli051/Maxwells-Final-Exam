"""Exact stratified vector reflection, independent of the finite element solve."""
import numpy as np
from scipy.constants import k,hbar,c
pi=np.pi
Tscale=2*pi*k/(hbar*c)*1.e-6
x0=np.arange(24)*pi/12
D=np.array([.60+.23*np.cos(x0),1.58+.55*np.cos(x0)])
T=np.array([430+190*np.sin(x0),285+145*np.sin(x0)])
I=np.eye(2)
freq=np.array([.15,.75,2.,6.5])

def weights():
    a,b=np.polynomial.legendre.leggauss(10)
    pts=[];w=[]
    for left,right in ((0,2.),(2.,7.),(7.,15.),(15.,32.)):
        pts.extend((a+1)*(right-left)*.5+left)
        w.extend((right-left)*.5*b)
    return np.array(pts),np.array(w)
absc,wt=weights()
az=(np.arange(16)+.173)*pi/16.
basis=np.exp(-2j*az)
perm=(np.arange(16)[None,:]-np.arange(16)[:,None])%16
harm=np.exp(2j*np.outer(pi*np.arange(16)/16,np.arange(1,5)))/8

def inv(A):
    x=A[...,0,0]*A[...,1,1]-A[...,0,1]*A[...,1,0]
    X=np.empty_like(A)
    X[...,0,0]=A[...,1,1]
    X[...,1,1]=A[...,0,0]
    X[...,0,1]=-A[...,0,1]
    X[...,1,0]=-A[...,1,0]
    return X/x[...,None,None]

def medium(base,contrast,p,kz=None):
    # C propagates the scaled tangential field through a homogeneous slab
    # according to E''=C E. Compute the principal square root algebraically.
    d=contrast*basis
    t=1+(base-1)*p*p
    f=base/t
    C=np.empty(d.shape+(2,2))
    C[...,0,0]=(base+d.real)/f
    C[...,0,1]=p*d.imag/f
    C[...,1,0]=p*d.imag
    C[...,1,1]=t-d.real*p*p
    s=np.sqrt(C[...,0,0]*C[...,1,1]-C[...,1,0]*C[...,0,1])
    C[...,0,0]+=s
    C[...,1,1]+=s
    Q=C/np.sqrt(C[...,0,0]+C[...,1,1])[...,None,None]
    Y=Q.copy()
    Y[...,0,:]*=f[...,None]
    if kz is None:return Y
    a=(Q[...,0,0]+Q[...,1,1])*.5
    d=np.sqrt((Q[...,0,0]-a)**2+Q[...,0,1]*Q[...,1,0])
    low=np.exp(-kz*(a-d))
    high=np.exp(-kz*(a+d))
    slope=-kz*low
    np.divide(low*np.expm1(-2*kz*d),2*d,out=slope,where=d>1.e-12)
    P=slope[...,None,None]*Q
    d=.5*(low+high)-slope*a
    P[...,0,0]+=d
    P[...,1,1]+=d
    return Y,P

def calc(h,j,W,d,T):
    step=2*d*T*Tscale
    n=np.arange(int(32/step)+1)
    z=(step*n[:,None]+absc).ravel()
    wt2=np.tile(wt,len(n))*z
    wt2[:len(wt)]*=.5
    s=np.repeat(n*T*Tscale,len(wt))[:,None]
    kap=z[:,None]/(2*d)
    p=s/kap
    osc=1/(1+(s/freq)**2)
    b=(1+.4*osc.sum(axis=1))[:,None]
    rotor=1/(1+(s/5.5)**2)
    top=medium(1+1.1*rotor,.50*rotor,p)
    V=I-2*inv(I+top)
    g=np.sqrt(1+(b-1)*p**2)
    bottom=np.zeros((len(s),1,2,2))
    bottom[...,0,0]=b/g
    bottom[...,1,1]=g
    for thick,kind,angle in zip(h[::-1],j[::-1],W[::-1]):
        Y,P=medium(b,angle*osc[:,kind,None],p,kap*thick)
        reflection=P@inv(Y+bottom)@(Y-bottom)@P
        bottom=Y@(I-reflection)@inv(I+reflection)
    U=I-2*inv(I+bottom)
    def det(a):return a[...,0,0]*a[...,1,1]-a[...,0,1]*a[...,1,0]
    prod=det(U)[:,None,:]*det(V)[:,perm]
    trace=sum(U[:,None,:,a,b]*V[:,:,b,a][:,perm] for a in range(2) for b in range(2))
    gap=np.exp(-z)[:,None,None]
    v=(wt2[:,None]*np.log1p(gap*(gap*prod-trace)).mean(axis=2))
    return np.stack([v[:len(absc)].sum(axis=0),v[len(absc):].sum(axis=0)])@harm

def spectrum(h,j,z,dh=0.,da=0.,dt=0.):
    H=h*(1.+.0006*dh)
    W=z*np.exp(.00045j*da*np.cos(np.arange(12)*1.83))
    return np.stack([calc(H,j,W,d,t*(1+.00050*dt))
                     for d,t in zip(D.ravel(),T.ravel())]).reshape(2,24,2,4)

def probes(h,j,W):
    def measure(s,k,angle):
        osc=1/(1+(s/freq)**2)
        b=1+.4*osc.sum()
        r=np.hypot(s,k)
        p=s/r
        q=np.sqrt(1+(b-1)*p*p)
        Yb=np.diag([b/q,q])
        transfer=[]
        for u,i,z in zip(h[::-1],j[::-1],W[::-1]):
            Y,P=(a[0,0] for a in medium(np.array([[b]]),
                    np.array([[z*osc[i]*np.exp(2j*(az[0]-angle))]]),
                    np.array([[p]]),np.array([[u*r]])))
            R=np.linalg.solve(Y+Yb,Y-Yb)
            Q=np.linalg.inv(I+P@R@P)
            transfer.append((I+R)@P@Q)
            Yb=Y@(I-P@R@P)@Q
        field=np.eye(2)[None,:,:]
        for E in transfer[::-1]:
            field=np.concatenate([field,E@field[-1:]],axis=0)
        if s==0:return field[:,0,0]
        a=np.array([np.cos(angle),np.sin(angle)])
        S=np.stack([a*p,np.array([-a[1],a[0]])])
        return np.linalg.inv(S)@field@S
    return dict(electrostatic=measure(0.,1.2,.39),traces=np.array(
        [measure(.75,.9,1.13),measure(2.2,1.55,.21),measure(4.6,.8,2.24)]))

def transport(H):
    # The mean current through the circle fixes the unwrapped rotation.
    n=8192
    x=(np.arange(n)+.5)*2*pi/n
    v=np.stack([H.sum(axis=2),H[:,:,0],H[:,:,1]])
    E=np.einsum('...m,mj->...j',v,np.exp(-1j*np.outer([1,2,3,4],x)),optimize=True).real
    E*=6.e8/(8*pi*D**2)[None,:,:,None]
    def distribution(w):
        p=np.exp(w-w.max(axis=-1,keepdims=True))
        return p/p.sum(axis=-1,keepdims=True)
    prob=distribution(-E)
    moment=prob@np.exp(1j*x)
    diff=prob-np.roll(prob,-1,axis=2)
    primitive=np.cumsum(diff,axis=-1)-.5*diff
    shift=np.sum(primitive*np.roll(distribution(E),-1,axis=2),axis=-1)
    return moment,primitive.mean(axis=-1)-shift
