"""Independent Maxwell solution via exact vertical admittances and sheet emission."""
import numpy as np

period = .410
cover,base = 1.330,1.450
shift = (2790.+21*np.arange(16))/1.e4
freq = np.r_[0.,shift,2*shift[0]+.0021*np.arange(31)]+1/1.030
ki = np.arange(16)
ii,jj = np.triu_indices(3,1)
dark = .00020
dose = 50.e6
centre = np.r_[np.full(3,2/9),np.full(3,np.sqrt(2)/18)]


def chip(pattern,u=0.,cut=17):
    m = np.arange(-cut,cut+1)
    diff = m[:,None]-m
    size = len(m)
    kx2 = (2*np.pi*m/period)**2
    material = []
    for row in pattern:
        M = np.eye(size,dtype=complex)*(3.05+row[1])
        for j in range(1,5):
            c = .5*(row[j+1]-1j*row[j+5])
            M += (diff==j)*c+(diff==-j)*c.conjugate()
        material.append(M)
    positions = np.r_[np.arange(151)/151,(np.arange(9)+.5)/9]
    G = np.exp(2j*np.pi*np.outer(positions,m))
    fields,ports = [],[]
    for l,k in enumerate(2*np.pi*freq):
        A = np.zeros((3,size,3,size),complex)
        for j,E in enumerate(material):
            eig,B = np.linalg.eigh(k*k*E-np.diag(kx2))
            q = np.sqrt(eig+.004j*k*k)
            phase = q*(pattern[j,0]+.0015*u)
            r = (B*(q/np.tan(phase)))@B.conj().T
            s = -(B*(q/np.sin(phase)))@B.conj().T
            A[j,:,j,:] += r
            A[j+1,:,j+1,:] += r
            A[j,:,j+1,:] += s
            A[j+1,:,j,:] += s
        for j,index in [(0,cover),(2,base)]:
            A[j,:,j,:] -= 1j*np.diag(np.sqrt((index*k)**2-kx2+0j))
        src = np.zeros((3,size),complex)
        side = 0 if l<17 else 1
        src[2*side,cut] = -2j*k*(cover,base)[side]
        V = np.linalg.solve(A.reshape(3*size,3*size),src.ravel()).reshape(3,size)
        R = V[[0,2],cut].copy()
        R[side] -= 1
        ports.append(R)
        fields.append(G@V[0])
    f = np.asarray(fields)
    Z = f[:,:-9]
    total = ki[:,None]+ki
    joint = Z[1:17,None,:]*Z[None,1:17,:]*Z[0].conj()*Z[17+total]
    kernel = .1j*2*np.pi*freq[17+total]/np.sqrt(cover*base)*joint.mean(-1)
    return np.asarray(ports),f[:,-9:],kernel


def amplitudes(kernel,source,masks,chirp,spectra):
    z = masks*source*np.exp(1j*np.broadcast_to(chirp,(len(masks),))[:,None]*((ki-7.5)/7.5)**2)
    B = z[:,:,None]*z[:,None,:]*kernel
    result = np.zeros((3,len(z),31),complex)
    for i in range(16):
        result[:,:,i:i+16] += spectra[:,i,None,None]*B[None,:,i,:]
    return result


def weights(A):
    gram = np.einsum('ima,jma->mij',A.conj(),A).real
    return np.c_[gram.diagonal(axis1=1,axis2=2),np.sqrt(2)*gram[:,ii,jj]]


def predict(M,T):
    return dose*(dark+np.vstack([M[:,:3].T,T@M.T]))


def optimum(M):
    live = M@centre
    d = (live+dark)*len(M)
    X = M.T/d
    C = np.linalg.inv(X@M)
    return len(M)*C@X,C,live.mean()


def unpack(T):
    S = np.zeros((len(T),3,3))
    for j in range(3):
        S[:,j,j] = T[:,j]
    S[:,ii,jj] = S[:,jj,ii] = T[:,3:]/np.sqrt(2.)
    return S
