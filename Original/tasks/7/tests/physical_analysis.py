"""Quantitative ray-wave comparisons for a directional dielectric microcavity."""

import numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d


def angular_distance(left,right,smooth=1.2):
    a,b=(gaussian_filter1d(np.asarray(x),smooth,mode="wrap") for x in (left,right))
    return float(.5*np.sum(abs(a-b)))


def beam_metrics(power):
    f=np.asarray(power,float)
    theta=(np.arange(len(f))+.5)*2*np.pi/len(f)
    a=(theta+np.pi)%(2*np.pi)-np.pi
    return {"fraction_20":float(f[abs(a)<=np.deg2rad(20)].sum()),
            "fraction_35":float(f[abs(a)<=np.deg2rad(35)].sum()),
            "mean_cos":float(np.dot(f,np.cos(theta))),
            "peak_degrees":float(a[np.argmax(gaussian_filter1d(f,1.,mode="wrap"))]*180/np.pi)}


def parity(signature):
    index=(-np.arange(len(signature)))%len(signature)
    p=np.vdot(signature,signature[index])
    return float(p.real),float(p.imag)


def phase_leakage(wave,ray,disk):
    a=np.asarray(wave["husimi"])
    p=np.asarray(wave["p"])
    mask=abs(p)<1/disk.n
    if ray["escape_phase"].shape!=a.shape or a[:,mask].sum()<=0:
        raise ValueError("Ray and wave phase-space axes differ or leakage is unresolved")
    # Fresnel weighting turns incidence density into the propagating flux.
    from disk_geometry import fresnel
    transmission=1-fresnel(p,disk.n,disk.polar)[0]
    hs=gaussian_filter(a*transmission[None,:],(1.8,1.8),mode=("wrap","nearest"))[:,mask]
    rp=gaussian_filter(ray["escape_phase"],(1.8,1.8),mode=("wrap","nearest"))[:,mask]
    hs=hs/hs.sum()
    rp=rp/rp.sum()
    overlap=float(np.sum(np.sqrt(hs*rp)))
    # Uniform-in-s / same-p-marginal is a meaningful physical null.
    marginal=np.broadcast_to(rp.mean(axis=0)[None,:],rp.shape)
    return {"wave_leak_fraction":float(a[:,mask].sum()),"fresnel_phase_overlap":overlap,
            "same_angle_uniform_boundary_overlap":float(np.sum(np.sqrt(hs*marginal)))}


def match_modes(coarse,fine):
    """Maximum coherent overlap in the fixed interior physical coordinate system."""
    result=[]
    for i,first in enumerate(coarse):
        if not fine:
            continue
        scores=[(float(abs(np.vdot(first["signature"],item["signature"]))),-abs(first["k"]-item["k"]),j)
                for j,item in enumerate(fine)]
        overlap,negative_distance,j=max(scores)
        second=fine[j]
        result.append({
            "coarse_idx":i,"fine_idx":j,"overlap":overlap,"frequency_distance":float(-negative_distance),
            "relative_Q_change":abs(second["Q"]/first["Q"]-1.),
            "angular_distance":angular_distance(first["far"].mean(0),second["far"].mean(0)),
            "Q":second["Q"],"parity":parity(second["signature"])[0],
        })
    return result


def orbit_trace(disk,husimi,orbit,delta):
    from scipy.ndimage import map_coordinates

    points=orbit["points"]
    s=disk.s_fraction(points[:,0])
    p=points[:,1]
    ns,np_rows=husimi.shape
    ring=np.concatenate([husimi,husimi,husimi],axis=0)
    scores=[]
    # Time-reversed and mirror-related representations are equivalent witnesses.
    for orientation in (1.,-1.):
        for mirror in (1.,-1.):
            u=(mirror*s[None,:]+delta[:,None])%1.
            v=np.broadcast_to((orientation*p[None,:]+1)/2,u.shape)
            values=map_coordinates(ring,np.array([ns*(1+u)-.5,np_rows*v-.5]),order=1,mode="nearest")
            scores.append(np.mean(values,axis=1))
    return np.max(scores,axis=0)


def scar_evidence(disk,wave,orbit_bank):
    if not orbit_bank:
        return {"resolved":False}
    shift=np.arange(64)/64
    h=np.asarray(wave["husimi"])
    traces=np.asarray([orbit_trace(disk,h,orb,shift) for orb in orbit_bank])
    # Every phase-shifted control searches the same orbit bank.
    # Score counts conditional spatial concentration at fixed p.
    norm=traces/np.maximum(traces[:,1:].mean(axis=1,keepdims=True),1e-15)
    idx=int(np.argmax(norm[:,0]))
    max_null=np.max(norm[:,1:],axis=0)
    score=float(norm[idx,0])
    orb=orbit_bank[idx]
    return {"resolved":True,"relative_localisation":score,"same_p_family_null95":float(np.quantile(max_null,.95)),
            "empirical_rank":float((1+np.sum(max_null>=score))/(1+len(max_null))),
            "period":orb["period"],"growth":orb["growth"],"closure":orb["closure"],
            "s_p":np.column_stack([disk.s_fraction(orb["points"][:,0]),orb["points"][:,1]]).tolist()}


def book_metrics(disk,modes_fine,rays,orbit_bank):
    data=[]
    for cand in modes_fine:
        k=cand["k"]
        combined=cand["far"].mean(0)
        ang=beam_metrics(combined)
        data.append({"k":[k.real,k.imag],"Q":cand["Q"],"field_confinement":cand["localization"],
                     "eigen_residual":cand["eigen_residual"],"parity":parity(cand["signature"])[0],
                     "angle":ang,"rays_vs_wave":angular_distance(rays["far"],combined),
                     "cross_circle":angular_distance(*cand["far"]),
                     "phase_compatibility":phase_leakage(cand,rays,disk),
                     "orbit_evidence":scar_evidence(disk,cand,orbit_bank)})
    return data


def evaluate_orbit(disk,claimed,wave,*,step=8e-6):
    from disk_geometry import advance

    s,p=np.asarray(claimed["points"],float).T
    phi=disk.phi_from_s(s)
    actual_phi,actual_p=advance(disk,phi,p)
    expected_phi=np.roll(phi,-1)
    expected_p=np.roll(p,-1)
    dphi=(actual_phi-expected_phi+np.pi)%(2*np.pi)-np.pi
    closure=float(np.max(np.hypot(dphi,actual_p-expected_p)))
    m=np.empty((2,2))
    origin=np.array([phi[0],p[0]])

    def loop(a,b):
        for _ in s:
            a,b=advance(disk,np.asarray(a),np.asarray(b))
        return np.array([float(a),float(b)])

    for column in range(2):
        d=np.eye(2)[column]*step
        forward=loop(*(origin+d))
        backward=loop(*(origin-d))
        change=forward-backward
        change[0]=(change[0]+np.pi)%(2*np.pi)-np.pi
        m[:,column]=change/(2*step)
    growth=float(np.max(np.abs(np.linalg.eigvals(m))))
    h=np.asarray(wave["husimi"])
    flux=abs(p).min()
    shift=np.arange(64)/64
    trace=orbit_trace(disk,h,{"points":np.column_stack((phi,p))},shift)
    return {"closure":closure,"expanding_eigenvalue":growth,"determinant":float(np.linalg.det(m)),
            "min_abs_p":float(flux),"claimed_relative_error":float(abs(growth/claimed["growth"]-1)),
            "localization_ratio":float(trace[0]/max(trace[1:].mean(),1e-30)),
            "localization_null90":float(np.quantile(trace[1:],.9)/max(trace[1:].mean(),1e-30)),
            "shifted_tail_fraction":float((1+np.count_nonzero(trace[1:]>=trace[0]))/len(trace))}
