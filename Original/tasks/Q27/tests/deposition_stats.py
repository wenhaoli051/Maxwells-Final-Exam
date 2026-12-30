"""Spectral deposition statistics in the common unit-power lead-channel basis."""

import numpy as np


def frequency_weights(frequencies):
    axes=np.asarray(frequencies,float)
    if axes.ndim!=1 or not len(axes) or not np.all(np.isfinite(axes)) or np.any(np.diff(axes)<=0):
        raise ValueError('Frequencies must be strictly increasing and finite')
    if len(axes)==1:
        return np.ones(1)
    diff=np.diff(axes)
    return np.r_[diff[0],diff[1:]+diff[:-1],diff[-1]]/(2*(axes[-1]-axes[0]))


def gram(transfer):
    z=np.asarray(transfer,complex)
    if z.ndim!=2 or min(z.shape)<1 or not np.isfinite(z).all():
        raise ValueError('Expected a finite complex transfer matrix')
    return z.conj().T@z


def positive_matrix(matrix):
    a=np.asarray(matrix,complex)
    if a.ndim!=2 or a.shape[0]!=a.shape[1] or not np.isfinite(a).all() or a.shape[-1]<2:
        raise ValueError('Expected a square finite Gram matrix')
    if np.linalg.norm(a-a.conj().T)>1e-10*max(np.linalg.norm(a),1.):
        raise ValueError('Non-Hermitian Gram matrix')
    values=np.linalg.eigvalsh(a)
    if values[0]<-1e-10*max(values[-1],1.) or values[-1]<=0:
        raise ValueError('The Gram matrix does not define a positive energy')
    return a


def broadband(matrix_list,frequencies):
    weights=frequency_weights(frequencies)
    bank=np.asarray([positive_matrix(x) for x in matrix_list])
    if len(bank)!=len(weights):
        raise ValueError('Exactly one Gram matrix per frequency is required')
    return np.einsum('f,fij->ij',weights,bank)


def eigensystem(matrix):
    a=positive_matrix(matrix)
    val,vec=np.linalg.eigh(a)
    v=vec[:,-1]
    p=np.argmax(abs(v)); v=v*np.conj(v[p])/abs(v[p])
    mean=float(np.trace(a).real/a.shape[0])
    return {'gain':float(val[-1]/mean),'eigenvalue':float(val[-1]),'mean':mean,'wavefront':v,
            'normalized_spectrum':val[::-1]/mean,'relative_eigengap':float((val[-1]-val[-2])/val[-1])}


def deposited(matrix,wavefront):
    h=positive_matrix(matrix)
    v=np.asarray(wavefront,complex)
    if v.shape!=(h.shape[0],) or not np.isfinite(v).all() or abs(np.linalg.norm(v)-1)>2e-6:
        raise ValueError('The fixed input must have unit power in the common channel basis')
    energy=np.vdot(v,h@v).real
    return float(energy),float(energy/(np.trace(h).real/len(v)))


def haar_unitaries(seed,count,basis):
    rng=np.random.default_rng(seed)
    for _ in range(count):
        z=rng.normal(size=(basis,basis))+1j*rng.normal(size=(basis,basis))
        q,r=np.linalg.qr(z); phase=np.diag(r)
        yield q*(phase/abs(phase))


def spectral_null(matrix_list,seed,orientation="u_dagger_h_u"):
    if orientation not in ("u_dagger_h_u", "u_h_u_dagger"):
        raise ValueError("Unknown unitary similarity convention")
    a=np.asarray(matrix_list,complex)
    dummy=[]
    for h,u in zip(a,haar_unitaries(seed,len(a),a.shape[-1]),strict=True):
        dummy.append(u.conj().T@h@u if orientation == "u_dagger_h_u" else u@h@u.conj().T)
    return np.asarray(dummy)


def variance_mechanism(ensembles,frequencies):
    raw=np.asarray(ensembles,complex)
    if raw.ndim!=4 or raw.shape[2]!=raw.shape[3] or raw.shape[1]!=len(frequencies):
        raise ValueError('Expect seed ? frequency ? common-basis ? common-basis matrices')
    n=raw.shape[-1]
    norm=np.trace(raw,axis1=-2,axis2=-1).real/n
    if not np.isfinite(raw).all() or not np.all(norm>0):
        raise ValueError('All single-frequency average deposition energies must be positive')
    centered=raw/norm[:,:,None,None]-np.eye(n)
    covariance=np.einsum('sfij,sgij->fg',centered.conj(),centered).real/(len(raw)*n)
    w=frequency_weights(frequencies)
    correlated=float(w@covariance@w)
    decorrelated=float(np.dot(w*w,covariance.diagonal()))
    mean_single=float(w@covariance.diagonal())
    if not min(correlated,decorrelated)>1e-13:
        raise ValueError('Unsupported zero covariance')
    return {'K':covariance,'broadband_variance':correlated,'independent_variance':decorrelated,
            'single_variance':mean_single,'offdiag_excess':correlated-decorrelated,
            'effective_count':mean_single/correlated,'independent_effective_count':mean_single/decorrelated}


def fixed_matrix_examples(regions, transmissions, freqs):
    area=eigensystem(broadband(regions,freqs))
    out=eigensystem(broadband([gram(t) for t in transmissions],freqs))
    unit_random=area['mean']
    return {'internally_optimized':area['gain'], 'exit_optimized_at_internal_target':deposited(broadband(regions,freqs),out['wavefront'])[0]/unit_random,
            'relative_eigengap':area['relative_eigengap']}

