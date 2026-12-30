"""Build and check the physical ridge model from independently computed Meep poles."""

import numpy as np

from active_array_study import LOSS, far_matrix, integrate, linears, tridiagonal


PUMPS = (.184, .206)


def modes(observation, number):
    poles=observation["matched_meep_poles"]
    expected=observation["analyzed_low_frequency_family"]
    if len(poles)!=number or len(expected)!=number:
        raise ValueError("The submitted pair does not have the required resolved branch count.")
    observed=np.asarray([pole["f"] for pole in poles])
    reference=np.asarray(expected)
    if number==2 and (np.diff(observed)[0]<=0 or np.diff(reference)[0]<=0):
        raise ValueError("Pair frequencies must be distinct in the measured fundamental family.")
    return observed,reference


def geometry_data(widths,gaps,join,loss,response):
    # Rebuild pairwise detuning from the actual isolated ridges in the same mesh.
    main_f=modes(response["main_single"],1)[0][0]
    partner_f=np.array([modes(response[f"passive_single_{j}"],1)[0][0] for j in range(4)])
    raw_main,ref_main=modes(response["main_pair"],2)
    kappa=.5*np.diff(raw_main)[0]
    if kappa<=0:
        raise ValueError("No resolved reference coupling.")
    errors=[abs(np.diff(raw_main)[0]/np.diff(ref_main)[0]-1.)]
    pairs=[(response["join_pair"],main_f,partner_f[0])]
    pairs.extend((response[f"passive_pair_{j}"],partner_f[j],partner_f[j+1]) for j in range(3))
    couplings=[]
    eta=[]
    for row,f1,f2 in pairs:
        measured, reference=modes(row,2)
        split=np.diff(measured)[0]
        errors.append(abs(split/np.diff(reference)[0]-1.))
        radicand=split**2-(f1-f2)**2
        eta.append(radicand/split**2)
        if radicand<=0:
            raise ValueError("The measured doublet cannot separate coupling from on-site detuning.")
        couplings.append(.5*np.sqrt(radicand)/kappa)
    onsite=np.r_[np.zeros(5),(partner_f-main_f)/kappa]
    h=tridiagonal(onsite,-np.r_[np.ones(4),couplings])
    gamma=np.r_[np.full(5,LOSS),LOSS+loss]
    w=np.r_[np.ones(5),widths]
    g=np.r_[np.full(4,.40),join,gaps]
    return h,gamma,w,g,main_f,errors,eta


def windows(time, a, target, aperture, angle):
    outputs=[]
    for lo,hi in ((.65,.82),(.82,1.)):
        kept=(time>=lo*time[-1]) & (time<=hi*time[-1])
        if np.count_nonzero(kept)<60:
            raise ValueError("Both late windows require enough independent observer samples.")
        amp=a[kept]
        power=np.sum(abs(amp[:,:5])**2,axis=1)
        fraction=abs(amp[:,:5]@target)**2/np.maximum(power,1e-25)
        radiation=np.mean(abs(amp@aperture)**2,axis=0)
        integral=np.trapz(radiation,angle)
        c=abs(angle)<=np.deg2rad(7)
        outputs.append({"ground_mean":float(np.mean(fraction)), "ground_p05":float(np.quantile(fraction,.05)),
                        "main_power":float(np.mean(power)),
                        "main_cv":float(np.std(power)/max(np.mean(power),1e-25)),
                        "central_fraction":float(np.trapz(radiation[c],angle[c])/max(integral,1e-25)),
                        "peak_angle_deg":float(np.rad2deg(angle[np.argmax(radiation)]))})
    return outputs


def qualified_geometry(design,response,control):
    h,gamma,w,g,main_f,errors,eta=geometry_data(*design,response)
    main=h[:5,:5]
    _, vectors=np.linalg.eigh(main)
    v=np.abs(vectors[:,0])
    threshold,second,stationary=linears(h,gamma)
    phi=float(abs(v@stationary[:5])**2/np.linalg.norm(stationary[:5])**2)
    angle, aperture=far_matrix(w,g,main_f)
    plain_angle, plain_aperture=far_matrix(w[:5],g[:4],main_f)
    detuned=h.copy()
    detuned[np.arange(5,9),np.arange(5,9)]+=1.10
    cases={"partner":(h,gamma,aperture,angle),
           "plain":(main,np.full(5,LOSS),plain_aperture,plain_angle),
           "detuned":(detuned,gamma,aperture,angle)}
    # The verifier chooses the initial conditions independently of the candidate.
    # No exact samplewise field phase is compared across independent initial seeds.
    seed_ids=control["heldout_seeds"]
    evidence={}
    for i,actual in enumerate(PUMPS,1):
        for j,seed in enumerate(seed_ids,1):
            for case,(model,decay,far,angles) in cases.items():
                t,a,_=integrate(model,decay,actual,seed)
                evidence[f"{case}_p{i}_seed{j}"]=windows(t,a,v,far,angles)
    return {"mesh_split_error_max":float(max(errors)),
            "min_radicand_fraction":float(min(eta)),
            "first_threshold":float(threshold), "second_threshold":None if second is None else float(second),
            "first_threshold_ground_overlap":phi, "heldout_dynamics":evidence}


def gates(report,control):
    data=report["heldout_dynamics"]
    target=[w for k,out in data.items() if k.startswith("partner_") for w in out]
    selectivity=[]
    output=[]
    for k,rows in data.items():
        if not k.startswith("partner_"):
            continue
        suffix=k.removeprefix("partner_")
        for qualifying,plain in zip(rows,data["plain_"+suffix],strict=True):
            selectivity.append(qualifying["ground_mean"]-plain["ground_mean"])
            output.append(qualifying["main_power"]/max(plain["main_power"],1e-25))
    first,second=report["first_threshold"],report["second_threshold"]
    lower_threshold_ratio=(second if second is not None else .55)/first
    return {
        "recognized_meep_coupling":report["mesh_split_error_max"]<=control["split_error_max"],
        "resolved_detuning_subtraction":report["min_radicand_fraction"]>=control["min_radicand_fraction"],
        "inphase_threshold_order":report["first_threshold_ground_overlap"]>=control["first_overlap_min"],
        "linear_competitor_margin":lower_threshold_ratio>=control["threshold_ratio_min"],
        "first_threshold_below_operating_pump":first<min(PUMPS),
        "persistent_inphase_emission":min(row["ground_p05"] for row in target)>=control["ground_p05_min"],
        "output_remains_above_floor":min(output)>=control["retained_ratio_min"],
        "limited_late_intensity_fluctuation":max(row["main_cv"] for row in target)<=control["power_cv_max"],
        "slow_axis_central_lobe":min(row["central_fraction"] for row in target)>=control["central_lobe_min"],
        "improves_on_same_pump_unpaired_control":min(selectivity)>=control["minimum_selectivity_delta"],
    }
