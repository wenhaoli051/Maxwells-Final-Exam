"""Cubic/quartic nodal guide and analytical Neumann-strip thermal Green function."""
import numpy as np
from scipy.sparse import diags,kron,coo_matrix,csr_matrix
from scipy.sparse.linalg import eigsh

def line(side,degree=4):
    x,w=np.polynomial.legendre.leggauss(9)
    u=np.linspace(-1.,1.,degree+1)
    def basis(z):
        F=[]
        for j in range(degree+1):
            a=np.polynomial.Polynomial.fromroots(np.delete(u,j))
            F.append(a/a(u[j]))
        return np.array([a(z) for a in F]).T,np.array([a.deriv()(z) for a in F]).T
    B,D=basis(x)
    M=B.T@(w[:,None]*B)
    S=D.T@(w[:,None]*D)
    pts=np.array([-10.,-side,side,10.])
    edges=np.r_[np.concatenate([np.linspace(a,b,int(np.ceil(b-a)),endpoint=False)
                                for a,b in zip(pts,pts[1:])]),10.]
    i=np.arange(len(edges)-1)
    h=np.diff(edges)*.5
    nds=degree*i[:,None]+np.arange(degree+1)
    a,b=np.broadcast_arrays(nds[:,:,None],nds[:,None,:])
    n=nds.max()+1
    mask=abs(edges[:-1]+h)<side
    def mat(T):
        y=coo_matrix((T.ravel(),(a.ravel(),b.ravel())),shape=(n,n)).tocsr()
        return y[1:-1,1:-1]
    def sample(xx):
        kk=np.searchsorted(edges,xx)-1
        L=basis((xx-edges[kk])/h[kk]-1)[0]
        f=np.zeros((len(xx),n))
        f[np.arange(len(xx))[:,None],nds[kk]]=L
        return f[:,1:-1]
    t=h[:,None,None]
    return mat(t*M),mat(S/t),mat(t*M*mask[:,None,None]),sample

def reconstruct(device):
    width,pitch,H=device
    X,K,G,ex=line(width/2)
    Y,J,F,ey=line(2.)
    k=2*np.pi/1.55
    A=kron(X,J)+kron(K,Y)-k*k*(1.468**2-1.444**2)*kron(G,F)
    B=kron(X,Y)
    a,v=eigsh(A.tocsc(),M=B.tocsc(),k=1,sigma=-1.24,tol=2.e-12,v0=np.ones(A.shape[0]))
    ne=np.sqrt(1.444**2-a[0]/k**2)
    mode=v[:,0].reshape(X.shape[0],Y.shape[0])
    if (ex(np.array([0.]))@mode@ey(np.array([0.])).T).item()<0:mode=-mode
    obs=ex(np.arange(-4.,5.))@mode@ey(np.arange(-3.,4.)).T
    rail=(np.arange(4)-1.5)*pitch
    length=4*pitch
    q=np.arange(1,241)*np.pi/length
    def temperature(j,x,y):
        src=(2/length)*np.sinc(q*H/(2*np.pi))*np.cos(q*(rail[j]+2*pitch))
        cy=np.sinh(q[:,None]*(25+y))/(q*np.cosh(33*q))[:,None]
        cx=np.cos(np.outer(x+2*pitch,q))
        return ((cx*src)@cy+(y+25)/length)/1.40
    t,g=np.polynomial.legendre.leggauss(28)
    x,y=t*width/2,2*t
    W=width*np.outer(g,g)*(ex(x)@mode@ey(y).T)**2
    phase=np.array([[np.sum(W*temperature(j,x+c,y)) for j in range(4)] for c in rail])
    phase*=1000*k*1.468*4.6e-5/ne
    temp=np.stack([temperature(j,np.linspace(-1.8*pitch,1.8*pitch,13),np.array([-17.,-5.,0.,4.,6.]))
                    for j in range(4)])
    return dict(neff=np.array([ne]),mode=obs,temp=temp,phase=phase)
