"""Protected vector Fourier replay of the primitive and folded cladding spectra."""

import math

import numpy as np
from scipy.linalg import eigh

from polygon_fourier_exact import polygon_coefficients


SAMPLES=tuple((.5*(i+j)/4,(j-i)/12) for i in range(5) for j in range(5-i))


def centered_repeats(parent,supercell):
    base,shapes=parent
    A=np.asarray(base,float)
    B=np.asarray(supercell,float)
    repeat=B@np.linalg.inv(A)
    if np.max(abs(repeat-np.rint(repeat)))>1e-7 or abs(np.linalg.det(repeat)-6)>1e-7:
        raise ValueError('Use a rectangular six-copy commensurate cell with the three-copy half translation')
    interior=[]
    inv=np.linalg.inv(B)
    for polygon in shapes:
        p=np.asarray(polygon,float)
        for i in range(-7,8):
            for j in range(-7,8):
                translated=p+np.array([i,j])@A
                center=translated.mean(axis=0)@inv
                if np.all(center>=-.5-1e-9) and np.all(center<.5-1e-9):
                    interior.append(translated)
    if len(interior)!=6*len(shapes):
        raise ValueError('The parent did not tile the actual folded cell')
    return interior


def material(vectors,polygons,cut):
    axes=np.asarray(vectors,float)
    G=np.linalg.inv(axes).T
    box=[2*math.ceil(x*cut+.85) for x in np.linalg.norm(axes,axis=1)]
    m,n=np.meshgrid(*(np.rint(np.fft.fftfreq(2*s+1)*(2*s+1)).astype(int) for s in box),indexing='ij')
    grid=np.stack((m,n),axis=-1)@G
    exact=sum(polygon_coefficients(p,grid) for p in polygons)/np.linalg.det(axes)
    eta=(1.-1./2.10)*exact
    eta[0,0]+=1./2.10
    if np.max(abs(eta[(m+n)%2!=0]))>2e-8:
        raise ValueError('The smaller modulated cell is not a half translation of the rectangle')
    return eta,G,box


def operator(reduced,beta,cut,env):
    eta,basis,rep=env
    half=[(k//2)+1 for k in rep]
    orders=np.array([(m,n) for m in range(-half[0],half[0]+1) for n in range(-half[1],half[1]+1)
                     if (m+n)%2==0],int)
    lattice=(orders+reduced)@basis
    keep=np.linalg.norm(lattice,axis=1)<=cut+1e-12
    lattice=lattice[keep]
    orders=orders[keep]
    vectors=np.column_stack((lattice,np.full(len(lattice),beta)))
    e0=np.cross(vectors,(0,1,0))
    e0/=np.linalg.norm(e0,axis=1)[:,None]
    e1=np.cross(vectors/np.linalg.norm(vectors,axis=1)[:,None],e0)
    curl=np.column_stack((np.cross(vectors,e0),np.cross(vectors,e1))).reshape((-1,3))
    modes=np.repeat(orders,2,axis=0)
    d=modes[:,None,:]-modes[None,:,:]
    M=(curl@curl.T)*eta[d[...,0]%eta.shape[0],d[...,1]%eta.shape[1]]
    if np.max(abs(M-M.conj().T))>1e-9:
        raise ValueError('Non-Hermitian dielectric matrix')
    return M,modes


def recurring_parent(reference,shared_cell,beta,cut,estimated_frequency):
    env=material(shared_cell,centered_repeats(reference,shared_cell),cut)
    M,modes=operator((0.,0.),beta,cut,env)
    primitive=np.asarray(reference[0])
    possible=modes@env[1]@primitive.T
    target=np.array([2./3,1./3])
    blocks=[]
    freqs=[]
    for s in (-1,1):
        phase=possible-s*target
        in_valley=np.linalg.norm(phase-np.rint(phase),axis=1)<1e-8
        f,v=eigh(M[np.ix_(in_valley,in_valley)],subset_by_index=(0,7),check_finite=False)
        f=np.sqrt(f)
        gap=np.abs(np.diff(f))
        eligible=[i for i in range(7) if abs((f[i]+f[i+1])/2-estimated_frequency)<.035]
        if not eligible:
            raise ValueError('Reported frequency does not identify either physical valley')
        i=min(eligible,key=lambda n:gap[n])
        stable=M[np.ix_(in_valley,~in_valley)]
        if np.max(abs(stable))>2e-8:
            raise ValueError('The isolated primitive Bloch sectors did not match')
        lifted=np.zeros((len(M),2),complex)
        lifted[in_valley]=v[:,i:i+2]
        blocks.append(lifted)
        freqs.append(f[i:i+2].tolist())
    return np.column_stack(blocks),modes,freqs


def study_cut(design,estimated,cut):
    cladding=design['uniform_samples']
    shared=cladding[0][1][0]
    beta=design['axial_slices'][1]
    valley,ref,frequencies=recurring_parent(design['parent'],shared,beta,cut,estimated)
    rows=[]
    for angle,(vectors,polygons) in cladding:
        env=material(vectors,polygons,cut)
        H,orders=operator(SAMPLES[0],beta,cut,env)
        if not np.array_equal(orders,ref):
            raise ValueError('Full-wave projection used inconsistent basis')
        f,v=eigh(H,subset_by_index=(0,16),check_finite=False)
        projection=valley.conj().T@v
        indices=sorted(np.argsort(np.sum(abs(projection)**2,axis=0))[-4:].tolist())
        mid=indices[1]
        sv=np.linalg.svd(projection[:,indices],compute_uv=False)
        coupling=np.linalg.svd(valley[:,:2].conj().T@H@valley[:,2:],compute_uv=False)
        bounds=[np.sqrt(f)[mid:mid+2].tolist()]
        for point in SAMPLES[1:]:
            H,_=operator(point,beta,cut,env)
            values=eigh(H,subset_by_index=(mid,mid+1),check_finite=False,eigvals_only=True)
            bounds.append(np.sqrt(values).tolist())
        rows.append({'angle':angle,'folded_plane_indices':indices,'middle_band':mid,
                     'quartet_overlap_min_sq':float(min(sv)**2),'same_interval_is_adjacent':indices[2]==mid+1,
                     'minimum_intervalley_singular_fraction':float(min(coupling)/max(max(coupling),1e-30)),
                     'sampled_interval':bounds})
    lower=max(row[0] for ph in rows for row in ph['sampled_interval'])
    upper=min(row[1] for ph in rows for row in ph['sampled_interval'])
    return {'cutoff_a_inverse':cut,'estimated_parent':frequencies,'rows':rows,'common_sampled_gap':[lower,upper]}


def two_cut_study(design,guess):
    results=[study_cut(design,guess,cut) for cut in (8.5,10.)]
    left=max(r['common_sampled_gap'][0] for r in results)
    right=min(r['common_sampled_gap'][1] for r in results)
    rows=[p for r in results for p in r['rows']]
    return {'parent_valley_doublets':all(np.ptp(np.asarray(r['estimated_parent']))<.003 for r in results),
            'connected_mass_quartet':all(p['same_interval_is_adjacent'] and p['quartet_overlap_min_sq']>.68
                                          and p['minimum_intervalley_singular_fraction']>.13 for p in rows),
            'common_sampled_gap':[left,right],'sampled_common_mass_gap':right-left>.00045,
            'independent_fourier_evidence':results}
