"""Independent theory and complex-field readout for the five frozen drive cases."""

from pathlib import Path
import sys

import numpy as np

TESTS = Path(__file__).resolve().parent
sys.path.insert(0,str(TESTS))
sys.path.insert(0,"/app/public")
from dynamic_readout import windowed_spectrum
from validate import PROTOCOL


COUNTS={"free_640":2,"free_800":2,"a_640":1,"a_800":1,"b_640":0}
BRANCH_ARGS={"free":0.,"drive_a":PROTOCOL["drive_amplitudes"]["drive_a"],
             "drive_b":PROTOCOL["drive_amplitudes"]["drive_b"]}
W = PROTOCOL["injected_w"]


def branch(book, amplitude):
    return next(x for x in book["rows"] if x["amplitude"]==amplitude)


def theoretical_book(study):
    continuum=study["branches"]["continuum"]
    free=branch(continuum,0.)
    startup=sorted((min(continuum["thresholds"],key=lambda r:abs(r["omega"]-w))
                   for w in free["positive_modes"]),key=lambda r:r["omega"])
    assert len(startup)==2 and abs(startup[0]["omega"]-startup[1]["omega"])>.1
    states={}
    for name,amp in BRANCH_ARGS.items():
        record=branch(continuum,amp)
        states[name]={
            "active_frequencies":record["positive_modes"],"active_powers":record["modal_powers"],
            "dormant_poles":sorted(record["suppressed_poles"]),
            "coherent_facet":record["monitored_outgoing"],"population":record["inversion"],
        }
        expected=("free","drive_a","drive_b").index(name)
        assert len(record["suppressed_poles"])==expected
        assert len(record["positive_modes"])==2-expected and record["residual"]<4e-7
        assert all(rate<0 for _,rate in record["suppressed_poles"])
    return {"passive_poles":[r["passive"] for r in startup],
            "thresholds":[[r["omega"],r["threshold"]] for r in startup],"stationary":states}


def close(a,b,rtol=0,atol=1e-8):
    aa,bb=np.asarray(a),np.asarray(b)
    return aa.shape==bb.shape and bool(np.allclose(aa,bb,rtol=rtol,atol=atol))


def tracked_dormant_poles_match(submitted, reference):
    """Match only the two startup branches; extras are unscored diagnostics.

    Keep the original real/imaginary tolerances and require distinct submitted
    entries for distinct tracked poles. Do not match different real/imaginary
    components to different entries.
    """
    if any(len(row) != 2 or not np.isfinite(row).all() or row[1] >= 0 for row in submitted):
        return False
    choices=[]
    for want in reference:
        choices.append([i for i,have in enumerate(submitted)
                        if abs(have[0]-want[0]) <= .015
                        and abs(have[1]-want[1]) <= 3e-5 + .20*abs(want[1])])
    def assign(position,used):
        return position == len(choices) or any(
            i not in used and assign(position+1,used|{i}) for i in choices[position])
    return assign(0,set())


def theorem_checks(a, reference):
    tests={
        "outgoing_passive_poles":close(a["passive_poles"],reference["passive_poles"],atol=.012)
            and all(row[1]<0 for row in a["passive_poles"]),
        "unsaturated_threshold_frequencies":close([r[0] for r in a["thresholds"]],
                                                   [r[0] for r in reference["thresholds"]],atol=.015),
        "unsaturated_threshold_inversion":close([r[1] for r in a["thresholds"]],
                    [r[1] for r in reference["thresholds"]],rtol=.08,atol=.0005)
            and all(0<r[1]<PROTOCOL["pump"] for r in a["thresholds"]),
    }
    for name,want in reference["stationary"].items():
        have=a["stationary"][name]
        tests[f"{name}/active_set"] = close(have["active_frequencies"],want["active_frequencies"],atol=.015)
        tests[f"{name}/facet_powers"] = close(have["active_powers"],want["active_powers"],rtol=.14,atol=.002)
        tests[f"{name}/signed_outgoing_dormant_poles"] = tracked_dormant_poles_match(
            have["dormant_poles"], want["dormant_poles"])
        tests[f"{name}/forced_faceted_complex_field"] = abs(complex(*have["coherent_facet"])-
            complex(*want["coherent_facet"]))<=.14*abs(complex(*want["coherent_facet"]))+.012
        tests[f"{name}/spatial_hole_burning"] = close(have["population"],want["population"],atol=.007)
    return tests


def observe(path,name):
    cfg=PROTOCOL["cases"][name]
    free=name.startswith("free_")
    trace=np.loadtxt(path/"field_trace.csv",delimiter=",",skiprows=1)
    inv=np.loadtxt(path/"field_inversion.csv",delimiter=",",skiprows=1)
    if (trace.ndim!=2 or trace.shape[1]!=7 or inv.ndim!=2 or inv.shape[1]!=4
        or not np.isfinite(trace).all() or not np.isfinite(inv).all()):
        raise ValueError("malformed stopped field or inversion")
    t=trace[:,0]
    total=t[-1]
    dt=PROTOCOL["dt_fraction"]/cfg["cells"]
    stride_dt=dt*(cfg["cells"]//10)
    if (abs(t[0]-dt)>1e-8 or not cfg["stop"]-1.1*stride_dt<total<=cfg["stop"]+dt
        or not np.allclose(np.diff(t),stride_dt,rtol=1e-5,atol=1e-8)):
        raise ValueError("wrong clock or incomplete trace")
    field=trace[:,1]+1j*trace[:,2]
    incoming=trace[:,3]+1j*trace[:,4]
    before=incoming[t<PROTOCOL["drive_start"]]
    after=incoming[t>PROTOCOL["drive_start"]+PROTOCOL["drive_ramp"]+stride_dt]
    required=PROTOCOL["drive_amplitudes"].get(cfg["amplitude"],0.)
    if np.any(before!=0.) or not close(abs(after),np.full(len(after),required),atol=2e-9):
        raise ValueError("incident trace does not follow the declared conditions")
    windows=[]
    for lo,hi in [(2750,3850),(3850,4975),(.67*cfg["stop"],.83*cfg["stop"]),(.83*cfg["stop"],cfg["stop"])]:
        use=(t>=lo)&(t<hi)
        windows.append(windowed_spectrum(t[use],field[use],W,not free and lo>PROTOCOL["drive_start"]))
    floor=max(1e-4,.005*sum(p["power"] for p in windows[1]["peaks"][:2]))
    lines=[sorted([[p["omega"],p["power"]] for p in win["peaks"] if p["power"]>=floor]) for win in windows]
    startup=lines[:2]
    sample=np.interp(PROTOCOL["observe"]["population_sample_x"],inv[:,0],inv[:,1]).tolist()
    return {"autonomous":lines[2:],"coherent_monitor":[w["at_drive_complex"] for w in windows[2:]],
            "population":sample},startup


def stable(windows):
    early,late=windows
    return len(early)==len(late) and all(abs(a-b)<.012 and abs(p-q)<max(.001,.17*q)
                                         for (a,p),(b,q) in zip(early,late,strict=True))


def pairs_agree(proposed,actual):
    return len(proposed)==len(actual) and all(close([a[0]],[b[0]],atol=.012)
               and close([a[1]],[b[1]],rtol=.12,atol=.001) for a,b in zip(proposed,actual,strict=True))


def observation_checks(a, reference, study):
    checks={}
    for name,truth in reference["observations"].items():
        given=a["observations"][name]
        wanted=COUNTS[name]
        branch_name=PROTOCOL["cases"][name]["amplitude"]
        nominal=PROTOCOL["drive_amplitudes"].get(branch_name,0.)
        cells=PROTOCOL["cases"][name]["cells"]
        matched=branch(study["branches"][f"yee_{cells}"],nominal)
        peaks=truth["autonomous"]
        checks[f"{name}/settled_mode_count"] = all(len(w)==wanted for w in peaks) and stable(peaks)
        checks[f"{name}/discrete_stationary_freqs"] = close([x[0] for x in peaks[-1]],
                                                 matched["positive_modes"],atol=.030)
        dormant=matched["suppressed_poles"]
        checks[f"{name}/decay_before_observation"] = (
            nominal==0. or len(dormant)==2-wanted and all(
                -pole[1]*(.67*PROTOCOL["cases"][name]["stop"]-6000)>=7 for pole in dormant))
        checks[f"{name}/complex_coherent_stability"] = (
            nominal==0. or abs(complex(*truth["coherent_monitor"][0])-complex(*truth["coherent_monitor"][1]))
                       < .12*abs(complex(*truth["coherent_monitor"][1])))
        checks[f"{name}/autonomous_spectral_measurements"] = all(pairs_agree(p,q)
                                  for p,q in zip(given["autonomous"],peaks,strict=True))
        checks[f"{name}/reported_coherent_component"] = all(abs(complex(*p)-complex(*q))<=.12*abs(complex(*q))+.004
                                  for p,q in zip(given["coherent_monitor"],truth["coherent_monitor"],strict=True))
        checks[f"{name}/reported_dynamic_inversion"] = close(given["population"],truth["population"],atol=.009)
        if name in reference["startup"]:
            checks[f"{name}/reported_unsettled_startup"] = all(pairs_agree(p,q)
                         for p,q in zip(a["startup"][name],reference["startup"][name],strict=True))
    left=reference["observations"]["a_640"]["autonomous"][-1]
    right=reference["observations"]["a_800"]["autonomous"][-1]
    checks["same_driven_autonomous_mode_across_grids"] = (len(left)==len(right)==1
        and abs(left[0][0]-right[0][0])<.035 and abs(left[0][1]-right[0][1])<.45*max(left[0][1],right[0][1]))
    return checks


def measured_book(submission):
    cases={}
    startup={}
    for name in PROTOCOL["cases"]:
        cases[name],pre=observe(submission/"cases"/name,name)
        if not name.startswith("free_"):
            startup[name]=pre
    return {"observations":cases,"startup":startup}
