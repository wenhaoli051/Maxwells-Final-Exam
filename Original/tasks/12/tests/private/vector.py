"""Cartesian nodal full-vector verification. Longitudinal component uses the i gauge."""
import numpy as np
from scipy.sparse import coo_matrix,bmat
from scipy.sparse.linalg import eigsh
from functools import lru_cache

class Domain:
    def __init__(self,h,t,p=4):
        self.p=p
        Y=np.r_[np.linspace(-.9,-.3,5),-.2,-.1,0.,t*np.arange(1,5)/4,t+np.arange(1,7)*.15]
        self.Y=Y
        n=len(Y)-1
        i,j=np.indices((12,n)).reshape(2,-1)
        a,b=np.indices((p+1,p+1)).reshape(2,-1)
        self.N=(12*p+1,n*p+1)
        self.n=np.prod(self.N)
        self.nodes=(p*i[:,None]+a)*self.N[1]+p*j[:,None]+b
        self.ix,self.iy=[v.ravel() for v in np.broadcast_arrays(self.nodes[:,:,None],self.nodes[:,None,:])]
        heights=Y[j+1]-Y[j]
        self.h=heights
        y=Y[j]+heights*.5
        self.index=np.where(y<0,np.where(y>-.1*h[i],1,0),np.where(y<t,2,3))
        self.inside=self.index==2
        self.eps=np.array([1.444,2.02,2.18,1.])[self.index]**2
        self.rho=np.array([2.2,3.1,5.6,0])[self.index]
        self.mu=self.rho*np.array([3.72,5.95,1.95,0])[self.index]**2
        self.la=self.rho*np.array([5.94,10.3,3.51,0])[self.index]**2-2*self.mu
        x=np.linspace(0,1,p+1)
        self.L=[]
        for l in range(len(x)):
            P=np.polynomial.Polynomial.fromroots(np.delete(x,l))
            self.L.append(P/P(x[l]))
        z,w=np.polynomial.legendre.leggauss(2*p+1)
        z=(z+1)/2
        B=np.stack([P(z) for P in self.L],1)
        D=np.stack([P.deriv()(z) for P in self.L],1)
        self.E=np.stack([np.kron(B,B),np.kron(D,B),np.kron(B,D)])
        self.scale=np.stack([np.ones_like(y),np.full_like(y,1/.15),1/heights])
        self.w=np.kron(w,w)*.25
        self.area=.15*heights
        self.grams=np.einsum('aqi,q,bqj->abij',self.E,self.w,self.E,optimize=True)
        self.matrices={}
    def gram(self,i,j,k):
        if (i,j,k) not in self.matrices:
            c=[1.,1./self.eps,self.rho,self.la,self.mu][k]
            s=c*self.area*self.scale[i]*self.scale[j]
            a=s[:,None,None]*self.grams[i,j]
            mat=coo_matrix((a.ravel(),(self.ix,self.iy)),shape=(self.n,)*2).tocsr()
            mat.eliminate_zeros()
            self.matrices[i,j,k]=mat
        return self.matrices[i,j,k]
    def pencil(self,beta,solid):
        k=2*beta if solid else beta
        blocks=[[None]*3 for _ in range(3)]
        def add(terms,w,r=1.):
            for i,a,t in terms:
                for j,b,u in terms:
                    Q=(r*t*u)*self.gram(a,b,w)
                    blocks[i][j]=Q if blocks[i][j] is None else blocks[i][j]+Q
        diag=[(0,1,1.),(1,2,1.),(2,0,-k)]
        if solid:
            add(diag,3)
            for term in diag:add([term],4,2.)
            add([(0,2,1.),(1,1,1.)],4)
            add([(2,1,1.),(0,0,k)],4)
            add([(2,2,1.),(1,0,k)],4)
        else:
            add(diag,0)
            add([(2,2,1.),(1,0,-k)],1)
            add([(0,0,k),(2,1,-1.)],1)
            add([(1,1,1.),(0,2,-1.)],1)
        mass=self.gram(0,0,2 if solid else 0)
        return bmat(blocks,format='csr'),bmat([[mass if i==j else None for j in range(3)] for i in range(3)],format='csr')
    def solve(self,A,M,mode,beta):
        g=np.ones((3,*self.N),bool)
        if mode==2:
            g[:,-1,:]=False;g[:,:,0]=False
            g[0,0,:]=False
            g[:,:,11*self.p+1:]=False
        else:
            g[0,-1,:]=False;g[1,:,[0,-1]]=False
            if mode==0:g[0,0,:]=False
            else:g[1:,0,:]=False
        keep=np.flatnonzero(g.ravel())
        def sub(Q):return Q[keep][:,keep].tocsc()
        d,U=eigsh(sub(A),M=sub(M),sigma=0 if mode==2 else (beta/2.19)**2,
                  k=4 if mode==2 else 1,tol=3.e-11,v0=np.random.default_rng(401).normal(size=len(keep)))
        store=np.zeros((len(d),3*self.n))
        store[:,keep]=U.T/np.sqrt(2)
        return np.sqrt(d),store.reshape(len(d),3,self.n)
    def sample(self,u,d=0):
        return (u[self.nodes]@self.E[d].T)*self.scale[d,:,None]
    def fields(self,beta):
        A,M=self.pencil(beta,False)
        waves=[];lights=[]
        J=self.inside
        W=2*self.area[:,None]*self.w
        for m in (0,1):
            freq,U=self.solve(A,M,m,beta)
            k=freq[0]
            waves.append(2*np.pi/k)
            r,s,v=U[0]
            E=np.stack([beta*self.sample(s)-self.sample(v,2),self.sample(v,1)-beta*self.sample(r),
                        self.sample(s,1)-self.sample(r,2)],axis=-1)
            E/=k*self.eps[:,None,None]
            E/=np.sqrt(np.sum(W*self.eps[:,None]*np.sum(E**2,axis=2)))
            lights.append(E)
        A,M=self.pencil(beta,True)
        omega,U=self.solve(A,M,2,beta)
        acoustic=[];F=np.empty((4,2,12,4,2))
        for j,(r,s,v) in enumerate(U):
            d=self.sample(r,1)+self.sample(s,2)-2*beta*self.sample(v)
            acoustic.append(np.stack([self.sample(i) for i in [r,s,v]],-1))
            for l,E in enumerate(lights):
                D=(E[J,:,:2]**2-.5*E[J,:,2:]**2)*2.18**4
                F[j,l]=np.einsum('eq,eqj->ej',(d*W)[J],D).reshape(12,4,2)
        def center(fields,last):
            return np.array(fields)[:,:,len(self.w)//2,:].reshape(len(fields),12,-1,3)[:,:,3:last,:]
        return np.array(waves),center(lights,12),omega/(2*np.pi),center(acoustic,11),F
