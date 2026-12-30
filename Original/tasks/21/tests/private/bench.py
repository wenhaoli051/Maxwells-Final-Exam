import os
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[key]='1'
from pathlib import Path
import numpy as np
from modal import chip,amplitudes,weights,predict,ii,jj


def make():
    root = Path(__file__).resolve().parent
    out = root.parent/'public'
    out.mkdir(exist_ok=True)
    rng = np.random.default_rng(170380)
    design = np.array([[.137,.56,.235,.079,-.035,.021,.117,-.032,.018,-.007],
                       [.161,.61,-.18,.037,.043,-.016,.149,.057,-.01,.008]])
    x = np.arange(16)
    source = .36*np.exp(-.41*((x-7.5)/7.5)**2+1j*(.28*np.sin(.67*x)+.06*np.cos(2.1*x)))
    masks = np.zeros((448,16),int)
    pool = set()
    for j in range(len(masks)):
        while True:
            ids = tuple(sorted(rng.choice(16,8,replace=False)))
            if ids not in pool:
                break
        masks[j,list(ids)] = 1
        pool.add(ids)
    chirp = rng.uniform(-4.8,4.8,len(masks))
    p = [[(3.6,.67,1.14),(7.1,.49,.87),(10.7,.90,.32)],
         [(4.8,.81,.37),(8.4,.47,1.31),(12.4,.64,.71)],
         [(2.5,.83,.72),(6.6,.62,.47),(13.8,.57,1.33)]]
    spectra = []
    for base,peaks in zip([.62,.49,.53],p):
        c = base+sum(a*g/(f-x-1j*g) for f,g,a in peaks)
        c[0] = c[0].real
        spectra.append(c)
    spectra = np.array(spectra)
    T = []
    for j in range(9):
        mean = rng.uniform(.3,1.,3)
        mean /= mean.sum()
        spread = rng.uniform(.15,.78)
        c = rng.dirichlet(6.*mean,32)
        C = (1.-spread)*c.T@c/len(c)+spread*np.diag(mean)
        C *= rng.uniform(.73,1.48)
        T.append(np.r_[C.diagonal(),np.sqrt(2.)*C[ii,jj]])
    T = np.array(T)
    kernel = chip(design)[2]
    Q = weights(amplitudes(kernel,source,masks,chirp,spectra))
    y = rng.poisson(predict(Q,T))
    np.savez(out/'bench.npz',chip=design,source=source,masks=masks,chirp=chirp,pure=y[:3],mix=y[3:])
    np.savez(root/'truth.npz',spectra=spectra,moments=T)


if __name__=='__main__':
    make()
