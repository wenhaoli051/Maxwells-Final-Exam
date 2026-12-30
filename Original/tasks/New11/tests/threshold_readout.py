"""Independent cold-pole seeds and exact dark-medium outgoing thresholds."""

import numpy as np
from scipy.optimize import root
from scipy.signal import find_peaks

from nonlinear_outgoing_cw_r1 import T_EFFECTIVE, WIDTH
from qw_linear_current_audit_r1 import K_EXTENT, integration, onsets


MATERIAL_RULES = ((31,1.2),(63,1.8))


def normalized_outgoing_witness(profile,k):
    index = np.asarray(profile)
    k = np.asarray(k)
    e,h = np.ones_like(k,dtype=complex),-np.ones_like(k,dtype=complex)
    for value in index:
        th = k*value*WIDTH/len(index)
        c,s = np.cos(th),1j*np.sin(th)
        e,h = c*e+s*h/value,s*value*e+c*h
    return (h-e)/np.maximum(np.abs(e)+np.abs(h),1.e-20)


def pole_seeds(profile,observed):
    """Use continuous optical field residual minima in addition to calibrated Harminv hints."""
    grid = np.linspace(*K_EXTENT,1601)
    residual = abs(normalized_outgoing_witness(profile,grid))
    landmarks,_ = find_peaks(-residual,prominence=.003)
    hints = list(grid[landmarks])
    hints += [2*np.pi*float(w['frequency_cycles_um']) for probe in observed for w in probe]
    merged = []
    for seed in sorted(hints):
        if K_EXTENT[0] <= seed <= K_EXTENT[1] and (not merged or seed-merged[-1]>.001):
            merged.append(seed)
    if not 3<=len(merged)<=52:
        raise ValueError('The fixed physical search band did not resolve a valid cold seed collection')
    return merged


def actual_cold_poles(profile,seeds):
    result = []
    for start in seeds:
        def equations(x):
            re,im = map(float,x)
            if not (K_EXTENT[0]-.15 < re < K_EXTENT[1]+.15 and -.5<im<.05):
                return 1.+abs(re-start),1.+abs(im)
            f = normalized_outgoing_witness(profile,complex(re,im))
            return float(np.real(f)),float(np.imag(f))

        for guess in (-.01,-.04,-.085):
            fit = root(equations,np.array([start,guess]),tol=5.e-10)
            k = complex(*fit.x)
            if (np.linalg.norm(equations(fit.x))<2.e-8 and K_EXTENT[0]<=k.real<=K_EXTENT[1]
                    and abs(k.real-start)<.05 and -.2<k.imag<0.):
                if all(abs(k-last)>2.e-4 for last in result):
                    result.append(k)
    return sorted(result,key=lambda z:z.real)


def complete_threshold_readout(index,observed,pump):
    seeds = pole_seeds(index,observed)
    cold = actual_cold_poles(index,seeds)
    if len(cold)<3:
        raise ValueError('The registered cold band resolves fewer than three independent poles')
    # The continuous search adds open poles with small residues in a particular Meep probe.
    # Keep original observed hints for thresholds just inside a scan boundary.
    tracked = [k.real for k in cold]
    tracked += [k for k in seeds if min(abs(k-z.real) for z in cold)>.012]
    found = {f'gauss_{order}':onsets(index,tracked,T_EFFECTIVE,integration(order,cutoff))
             for order,cutoff in MATERIAL_RULES}
    passed_criteria = {kind:[x for x in rows if x['effective_threshold_current_a_cm2']<pump]
                       for kind,rows in found.items()}
    return {'seed_k_rad_per_um':seeds,'cold_poles_k_real_imag_per_um':[[x.real,x.imag] for x in cold],
            'all_onsets':found,'under_common_pump':passed_criteria,
            'at_least_three_both_rules':all(len(x)>=3 for x in passed_criteria.values())}
