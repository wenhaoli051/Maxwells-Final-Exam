"""Independent even-sector tensor spectral elements. All interfaces are fitted."""
import numpy as np
from scipy.sparse import kron,csc_matrix
from scipy.sparse.linalg import eigsh
from numpy.polynomial.legendre import Legendre,legvander,leggauss


class Elements:
    def __init__(self,points,sym=False,p=5):
        x = self.x = np.array(points)
        self.p = p
        self.V = np.linalg.inv(legvander(np.r_[-1.,Legendre.basis(p).deriv().roots(),1.],p))
        self.start = 0 if sym else 1
        q,w = leggauss(2*p+2)
        self.nodes = (x[:-1,None]+np.diff(x)[:,None]*(q+1.)/2).ravel()
        self.weights = np.outer(np.diff(x)/2,w).ravel()
        self.E = self.evaluate(self.nodes)
        self.G = self.evaluate(self.nodes,True)

    def evaluate(self,a,derivative=False):
        p = self.p
        row = np.searchsorted(self.x[1:],a)
        dx = np.diff(self.x)[row]
        y = 2*(a-self.x[row])/dx-1.
        R = np.zeros((len(a),1+p*(len(self.x)-1)))
        if derivative:
            Y = np.array([Legendre.basis(i).deriv()(y) for i in range(p+1)]).T*(2/dx)[:,None]
        else:
            Y = legvander(y,p)
        R[np.arange(len(a))[:,None],p*row[:,None]+np.arange(p+1)] = Y@self.V
        return R[:,self.start:-1]

    def matrix(self,a=-10.,b=10.,diff=False):
        w = self.weights*((self.nodes>a)&(self.nodes<b))
        E = self.G if diff else self.E
        return csc_matrix(E.T@(w[:,None]*E))


def simulate(guide,u=0.):
    W,w,H,h,B = guide
    b,d,e = B/2,w/2+.008*u,W/2+.008*u
    top = H+h+.003*u
    x = Elements([0,b/2,b,(b+d)/2,d,(d+e)/2,e,e+.08,e+.18,e+.34,e+.56,e+.88,e+1.34,e+2.,4.],True)
    y = Elements([-3.,-1.8,-1.,-.63,-.37,-.19,-.08,0.,H/2,H-.04,H,(H+top)/2,
                  top-.03,top,top+.08,top+.19,top+.37,top+.63,top+1.,top+1.8,3.])
    def prod(a,b):
        return kron(a,b,format='csc')
    mx,my = x.matrix(),y.matrix()
    K = prod(x.matrix(diff=True),my)+prod(mx,y.matrix(diff=True))
    M = prod(mx,my)
    Q = prod(x.matrix(b=e),y.matrix(0.,H))+prod(x.matrix(b=d),y.matrix(H,top))
    R = prod(x.matrix(b=b),y.matrix(H-.04,top-.03))
    beta = []
    omega = 2*np.pi*.299792458/1.557
    offsets = np.array([-.014,0.,.014])
    kval = (omega+offsets)/.299792458
    initial = np.random.default_rng(441).normal(size=M.shape[0])
    for k,dw in zip(kval,offsets):
        n = 1.997+dw*(.030+.002*dw)
        m = 1.444+dw*(.015-.008*dw)
        op = K-k*k*(n*n*Q+m*m*(M-Q))
        vals,vec = eigsh(op,M=M,k=1,sigma=-(k*n)**2,v0=initial,tol=1.e-12)
        beta.append(np.sqrt(-vals[0]))
        if dw==0:
            f = vec[:,0]
            f /= np.sqrt(2*f@(M@f))
            implant = 2*f@(R@f)
            C = f.reshape(mx.shape[0],my.shape[0])
            sx = x.evaluate(abs(np.linspace(-1.2,1.2,9)))
            sy = y.evaluate(np.linspace(-.30,.70,9))
            sample = sx@C@sy.T
            sample *= np.sign(sample[4,4])
            core = (y.nodes>0.)&(y.nodes<np.where(x.nodes[:,None]<d,top,
                                                  np.where(x.nodes[:,None]<e,H,0.)))
            fourth = 2*np.sum(core*np.outer(x.weights,y.weights)*(x.E@C@y.E.T)**4)
    group = .299792458*(beta[2]-beta[0])/.028
    b2 = (beta[0]+beta[2]-2*beta[1])/.014**2
    return np.array(beta)/kval,sample,np.array([group,b2,implant,1/fourth,2*np.pi*.24*fourth/1.557])
