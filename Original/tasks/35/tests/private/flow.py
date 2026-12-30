"""Independent interaction-picture Runge-Kutta solver with real variations."""
import numpy as np
from scipy.fft import fft,ifft

K = np.arange(1,36)
nu = np.fft.fftfreq(512,1/16)
omega = nu*2*np.pi
scale = np.sqrt(32.)


def propagate(spectrum,param,length,nsteps):
    d = length/nsteps
    half = np.exp(.25*d*(1j*param[1]*omega**2-.32))[:,None]
    strength = param[-1]
    def rhs(a):
        u = fft(a,axis=0)/scale
        y = u[:,:1]
        P = abs(y)**2
        out = np.empty_like(u)
        out[:,:1] = P*y
        if u.shape[1]>1:
            out[:,1:] = (2*P)*u[:,1:]+(y*y)*u[:,1:].conj()
        return (1j*strength*scale)*ifft(out,axis=0)
    for _ in range(nsteps):
        mid = half*spectrum
        a = half*rhs(spectrum)
        b = rhs(mid+d*.5*a)
        c = rhs(mid+d*.5*b)
        e = rhs(half*(mid+d*c))
        spectrum = half*(mid+(d/6)*(a+2*b+2*c))+(d/6)*e
    if not np.isfinite(spectrum).all():
        raise ValueError('unresolved propagation')
    return spectrum


def cycle(x,par,setup,R,frac=0.,linear=False,steps=360):
    L,P,s,_,phase,delay = setup
    base = np.zeros((35,72 if linear else 1),complex)
    base[:,0] = x
    if linear:
        base[:,1:36] = np.eye(35)
        base[:,36:71] = 1j*np.eye(35)
    inputs = []
    for side in (0,1):
        start = base[:,0].copy()
        sat = s*par[3]
        gain = L*par[2]*P*(1.+frac)
        energy = np.sum(abs(start)**2)
        exponent = .5*gain/(1+energy/sat)
        if linear:
            de = 2*(start.conj()@base[:,1:]).real
            change = -exponent*de/(sat+energy)
            change[-1] += exponent
            base[:,1:] += start[:,None]*change
        a = np.zeros((512,base.shape[1]),complex)
        idx = K if side==0 else -K
        a[idx] = base*np.exp(exponent)
        X = propagate(a,par,L,steps)
        inputs.append(X[:,0].copy())
        base = X[-idx]*R[side,:,None]
    base *= np.exp(1j*(phase+delay*omega[K]))[:,None]
    result = dict(next=base[:,0],incident=np.array(inputs))
    if linear:
        Y = np.vstack((base.real,base.imag))
        J = Y[:,1:71]
        driven = []
        for r in [.013,.061,.23]:
            op = np.diag(np.full(70,np.exp(2j*np.pi*r)))-J
            driven.append(np.linalg.solve(op,Y[:,71]))
        result.update(tangent=J,response=np.array(driven))
    return result


def output(incident,mirror,compressor):
    T = np.ones((2,512))
    T[0,-K] -= abs(mirror[0])**2
    T[1,K] -= abs(mirror[1])**2
    raw = incident*np.sqrt(T)
    return raw*np.exp(.5j*compressor*omega**2)


def autocorrelation(extracted):
    corr = np.zeros((2,5,33))
    for j,shift in enumerate(np.linspace(-.12,.12,5)):
        a = extracted*np.exp(.5j*shift*omega**2)
        p = abs(fft(a,axis=1))**2
        for k in range(33):
            corr[:,j,k] = np.sum(p*np.roll(p,k-16,axis=1),axis=1)/np.sum(p*p,axis=1)
    return corr


def shape_score(x,y):
    corr = abs(fft(x.conj()*y,n=8192)).max()
    return corr**2/(np.sum(abs(x)**2)*np.sum(abs(y)**2))


def features(spectrum):
    power = abs(spectrum)**2
    energy = power.sum(axis=1)
    centre = power@nu/energy
    rms = np.sqrt(np.sum(power*(nu-centre[:,None])**2,axis=1)/energy)
    I = abs(fft(spectrum,axis=-1))**2
    I = np.concatenate([I[:,-5:],I],axis=1)
    windows = np.lib.stride_tricks.sliding_window_view(I,6,axis=1).sum(axis=-1)
    fraction = windows.max(axis=1)/(energy*512)
    wings = power[:,abs(nu)>6.5].sum(axis=1)/energy
    return energy,fraction,rms,wings
