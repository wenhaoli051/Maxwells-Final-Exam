"""Use one transverse confinement estimate to test a common linear QW current calibration."""

import argparse
import json
from pathlib import Path
import time

import numpy as np
from scipy.constants import speed_of_light
from scipy.optimize import brentq, root

from constant_flux_cold_basis_audit_r1 import digest
from quantum_well_sheet_model import (GAP_EV, homogeneous_passive_facet_gain_target, quadrature, quasi_fermi_levels,
                                       steady_unsaturated_sheet_density, susceptibility_sheet)


RESONATOR_UM = 10.
WAFER_CORE_UM = .400
WAFER_QW_UM = .012
CAL_LAMBDA_UM = .8333333333333333
K_EXTENT = 2*np.pi/np.array([.866,.782])
UNIFORM_THRESH_A_CM2 = 104.
PAPER_DISORDER_THRESH_A_CM2 = 96.
OMEGA_REFERENCE = 2*np.pi*speed_of_light*1.e6/CAL_LAMBDA_UM
OMEGA_PER_K = speed_of_light*1.e6

# Gehrsitz et al. Table III at 23 C. x, A, C1, E1^2, C0, E0^2,
# inverse micrometre units as in that table. Eq 13 uses binary values.
DISPERSION_ROWS = np.array([[.334,3.3646,50.37298,7.835,.0912,2.383],
                            [.410,4.5043,36.7799,7.151,.0677,2.626],
                            [.427,4.2524,38.5382,7.227,.0552,2.607],
                            [.615,2.9993,59.0641,9.791,.2833,3.600]])


def alloy_index(x, wavelength_um):
    photon_2 = wavelength_um**-2
    fraction,a,c1,e1_2,c0,e0_2 = DISPERSION_ROWS.T
    # Interpolate measured n^2 at the requested wavelength, not coefficients
    # of individually nonunique fits to different compositions.
    r = (1.-fraction)*.00155/(.000724-photon_2) + fraction*.00261/(.001331-photon_2)
    values = a + c0/(e0_2-photon_2) + c1/(e1_2-photon_2) + r
    return float(np.sqrt(np.interp(x,fraction,values)))


def transverse_overlap():
    core, cladding = (alloy_index(x,CAL_LAMBDA_UM) for x in (.37,.55))
    half = WAFER_CORE_UM/2
    k = 2*np.pi/CAL_LAMBDA_UM
    v = k*half*np.sqrt(core**2-cladding**2)
    u = brentq(lambda a:a*np.tan(a)-np.sqrt(v*v-a*a),0.,min(v,np.pi/2)-1.e-10)
    ky = u/half
    q = np.sqrt(v*v-u*u)/half
    integral = half + np.sin(2*u)/(2*ky) + np.cos(u)**2/q
    # Average |E|² over the actual thin well instead of enforcing a delta.
    half_qw = WAFER_QW_UM/2
    average_in_well = .5 + np.sin(2*ky*half_qw)/(4*ky*half_qw)
    return {"n_core":core,"n_cladding":cladding,"ky_rad_per_um":float(ky),
            "evanescent_decay_per_um":float(q),"effective_sheet_thickness_m":float(1.e-6*integral/average_in_well),
            "approximation":"symmetric two-index TE0 guide, method-wafer composition, thin QW perturbation"}


def integration(order, cutoff):
    low,wlow = quadrature([0.,.20],order)
    tail,wtail = quadrature([0.,cutoff-.20],max(64,order))
    return np.r_[low,tail+.20],np.r_[wlow,wtail]


def dielectric(k,current,eff_thickness,rule):
    energy, weights = rule
    # Current passed here is already the *effective* (injected) current.
    n = steady_unsaturated_sheet_density(current,1.)
    return susceptibility_sheet(k*OMEGA_PER_K,n,energy,weights,OMEGA_REFERENCE)/eff_thickness


def residual(k,current,index,thickness,rule):
    n = np.sqrt(index**2+dielectric(k,current,thickness,rule))
    arg = k*n*RESONATOR_UM/len(index)
    cs, sn = np.cos(arg), 1j*np.sin(arg)
    e,h = 1.+0j, -1.+0j
    for ci,si,ni in zip(cs,sn,n,strict=True):
        e,h = ci*e+si/ni*h, ni*si*e+ci*h
    return (h-e)/max(abs(e)+abs(h),.01)


def onsets(index, k_guess, thickness, rule):
    records = []
    for seed_k in k_guess:
        for initial in (15.,50.,100.):
            def equations(x):
                k,current = x[0],100.*x[1]
                if current<0 or current>500 or k<K_EXTENT[0]-.05 or k>K_EXTENT[1]+.05:
                    return (2.+abs(k-seed_k),2.+abs(current/100.-.4))
                result = residual(k,current,index,thickness,rule)
                return result.real,result.imag

            ans = root(equations,(seed_k,initial/100.),tol=2.e-9)
            k,current_scaled = map(float,ans.x)
            r = float(np.linalg.norm(equations(ans.x)))
            if r<2.e-7 and abs(k-seed_k)<.07 and K_EXTENT[0]<k<K_EXTENT[1] and current_scaled>0:
                if all(abs(k-row["k_rad_per_um"])>1.e-4 for row in records):
                    records.append({"k_rad_per_um":k,"wavelength_um":float(2*np.pi/k),
                                    "effective_threshold_current_a_cm2":100.*current_scaled,
                                    "outgoing_boundary_relative_residual":r})
                break
    return sorted(records,key=lambda row:row["effective_threshold_current_a_cm2"])






