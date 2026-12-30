"""Private independent frequency bank and physical/statistical diagnostics for Q27."""

from dataclasses import replace
from concurrent.futures import ProcessPoolExecutor
import os

import numpy as np

from deposition_stats import broadband, deposited, eigensystem, frequency_weights, gram, spectral_null, variance_mechanism
from waveguide import Guide, deposition, targets
from recursive_scattering import recursive_fields


DEPTHS=(.30,.60,.82)
TRAIN=np.arange(92,109)/100
HOLD=np.arange(925,1080,10)/1000
MECHANISM=np.arange(92,109,2)/100
BANDS={"mono":(.999999,1.000001),"mid":(.959999,1.040001),"wide":(.919999,1.080001)}
ENSEMBLE=(109,127,149,167,181,193,211,229,251,277,293,311)


def select(frequencies,band):
    a,b=BANDS[band]
    return (frequencies>=a)&(frequencies<=b)


def split_masks(guide):
    x,y=guide.coordinates
    split={}
    for d in DEPTHS:
        near=abs(x-d*guide.length)<.56
        low=np.logical_and(y>.16*guide.width,y<.33*guide.width)
        high=np.logical_and(y>.67*guide.width,y<.84*guide.width)
        split[d]=(near[:,None]&low[None,:],near[:,None]&high[None,:])
    return split


def bank(guide,frequencies,save_fields=False):
    fbank={"transmission":[],**{key:[] for key in targets(guide)}}
    resolution={}
    field_rows={f"{d:.2f}":[] for d in DEPTHS}
    split=split_masks(guide)
    split_gram={f"{d:.2f}":[[],[]] for d in DEPTHS}
    for f in frequencies:
        resolved=recursive_fields(guide,float(f))
        field=resolved["fields"]
        fbank["transmission"].append(gram(resolved["t"]))
        for name,z in deposition(guide,field).items():
            fbank[name].append(gram(z))
        for d in DEPTHS:
            key=f"{d:.2f}"
            region=targets(guide)["spot-"+key]
            field_rows[key].append(field[region,:].mean(0))
            for j,mask in enumerate(split[d]):
                z=field[mask,:]*np.sqrt(guide.epsilon[mask,None])*guide.h
                split_gram[key][j].append(gram(z))
        resolution[f"{f:.5f}"]={key:val for key,val in resolved.items() if key not in ("fields","r","t")}
        if save_fields:
            yield f,field
    yield {
        "frequencies":np.asarray(frequencies),
        "grams":{name:np.asarray(rows) for name,rows in fbank.items()},
        "split_grams":{name:np.asarray(rows) for name,rows in split_gram.items()},
        "spots":{name:np.asarray(rows) for name,rows in field_rows.items()},
        "resolution":resolution,
    }


def collect(guide,frequencies):
    return next(bank(guide,frequencies))


def _ensemble_row(inputs):
    guide,freqs=inputs
    return collect(guide,freqs)


def ensemble_bank(guide,frequencies,workers=None):
    workers=workers or int(os.environ.get("Q27_WORKERS","2"))
    inputs=[(replace(guide,seed=seed),frequencies) for seed in ENSEMBLE]
    with ProcessPoolExecutor(max_workers=workers) as work:
        return list(work.map(_ensemble_row,inputs))




def compare_design(vecs,ref,blind):
    results={}
    for region,rows in vecs.items():
        results[region]={}
        for label,v in rows.items():
            axes=ref["frequencies"]
            ix=select(axes,label)
            h=broadband(ref["grams"][region][ix],axes[ix])
            chosen,enhance=deposited(h,v)
            optimum=eigensystem(h)
            row={"gain_train":enhance,"optimal_fraction_train":chosen/optimum["eigenvalue"],
                 "train_eigengap":optimum["relative_eigengap"]}
            if label!="mono":
                bx=blind["frequencies"]
                j=select(bx,label)
                hblind=broadband(blind["grams"][region][j],bx[j])
                target,holdgain=deposited(hblind,v)
                target_calc,tgain=deposited(hblind,design_one(ref,region,label))
                mean=float(np.trace(hblind).real/hblind.shape[0])
                exit_v=design_one(ref,"transmission",label)
                _,exit_gain=deposited(hblind,exit_v)
                mono_v=design_one(ref,region,"mono")
                _,mono_gain=deposited(hblind,mono_v)
                row.update(gain_hold=holdgain,against_training_eigenchannel=target/target_calc,
                           benchmark_hold_gain=tgain,exit_only_gain=exit_gain,narrow_only_gain=mono_gain,
                           against_random=target/mean)
            results[region][label]=row
    return results


def design_one(ref,region,label):
    axes=ref["frequencies"]
    keep=select(axes,label)
    return eigensystem(broadband(ref["grams"][region][keep],axes[keep]))["wavefront"]


def compact_stats(ref,rows,orientation="u_dagger_h_u"):
    out={}
    freqs=ref["frequencies"]
    w=frequency_weights(freqs)
    n=ref["grams"]["transmission"].shape[-1]
    for d in DEPTHS:
        key=f"{d:.2f}"
        out[key]={}
        for kind in ("area","spot"):
            region=kind+"-"+key
            samples=np.array([row["grams"][region] for row in rows])
            stats=variance_mechanism(samples,freqs)
            alternative=[]
            for i,sample in enumerate(samples):
                null=spectral_null(sample,83047+i,orientation=orientation)
                alternative.append(eigensystem(broadband(null,freqs))["gain"])
            originals=[eigensystem(broadband(sample,freqs))["gain"] for sample in samples]
            spectra=eigensystem(broadband(ref["grams"][region],freqs))
            offdiag=stats["offdiag_excess"]
            out[key][kind]={"effective_count":stats["effective_count"],
                            "independent_count":stats["independent_effective_count"],
                            "variance_ratio":stats["broadband_variance"]/stats["independent_variance"],
                            "correlated_gain":float(np.mean(originals)),
                            "spectral_null_gain":float(np.mean(alternative)),
                            "offdiag_excess":offdiag,
                            "single_case_gain":spectra["gain"],
                            "K":stats["K"]}
        # Average same-point field covariance over individual structures, in a fixed input basis.
        f=np.array([sample["spots"][key] for sample in rows])
        power=np.sum(abs(f)**2,axis=-1)
        coherence=abs(np.einsum("sfi,sgi->sfg",f.conj(),f))**2/(power[:,:,None]*power[:,None,:])
        out[key]["same_spot_field_correlation"]=float(w@coherence.mean(0)@w)
        shot=np.array([sample["split_grams"][key] for sample in rows])
        traces=np.trace(shot,axis1=-2,axis2=-1).real
        centered=shot*n/traces[:,:,:,None,None]-np.eye(n)
        # Shared Haar input across frequency and distant halves, conditioning on each structure.
        measured=np.einsum("sfij,sgij->fg",centered[:,0].conj(),centered[:,1]).real/(len(rows)*n*(n+1))
        out[key]["distant_areas_intensity_correlation"]=float(w@measured@w)
    return out


def grid_check(main,fine):
    axes=main["frequencies"]
    discrepancies={}
    for d in DEPTHS:
        region=f"area-{d:.2f}"
        a,b=(x["grams"][region] for x in (main,fine))
        p,q=(eigensystem(broadband(x,axes))["gain"] for x in (a,b))
        v=eigensystem(broadband(a,axes))["wavefront"]
        _,gain=deposited(broadband(b,axes),v)
        discrepancies[region]={"independent_fine_gain":q,"coarse_gain":p,
                               "relative_change_optimum":abs(q/p-1),
                               "relative_fine_energy_using_coarse_v":gain/q}
    return discrepancies


def to_builtin(data):
    if isinstance(data,dict):
        return {k:to_builtin(v) for k,v in data.items()}
    if isinstance(data,np.ndarray):
        return data.tolist()
    return data
