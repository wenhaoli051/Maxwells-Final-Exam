"""Public reproducibility fixture for the specified random fiber link."""

import numpy as np


def block_haar(rng, count, degeneracies):
    d = sum(degeneracies)
    value = np.zeros((count,d,d),dtype=complex)
    start = 0
    for n in degeneracies:
        z = rng.normal(size=(count,n,n))+1j*rng.normal(size=(count,n,n))
        try:
            q,r = np.linalg.qr(z)
        except (ValueError,np.linalg.LinAlgError):
            pairs = [np.linalg.qr(matrix) for matrix in z]
            q,r = (np.stack(part) for part in zip(*pairs))
        diag = np.diagonal(r,axis1=-2,axis2=-1)
        q *= (diag/abs(diag))[:,None,:]
        value[:,start:start+n,start:start+n]=q
        start += n
    return value


def make_inputs(seed,count,periods,degeneracies):
    """First draw a shared error, then local errors, then the two Haar coats per edge."""
    rng = np.random.Generator(np.random.PCG64(seed))
    gain = len(degeneracies)
    systematic = rng.normal(size=(count,gain))
    local = rng.normal(size=(2*periods,count,gain))
    edges = [(block_haar(rng,count,degeneracies),block_haar(rng,count,degeneracies))
             for _ in range(4*periods-1)]
    return systematic,local,edges
