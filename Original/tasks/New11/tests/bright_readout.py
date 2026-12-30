"""Independently reconstruct a proposed bright state from its two scalar left initial conditions."""

import numpy as np
from scipy.optimize import brentq

from nonlinear_outgoing_cw_r1 import C, COHERENT, GAUSS_W, GAUSS_X, RELAX, WIDTH, Material, sheet


def reconstruct(index, splits, k, outgoing_left, pump):
    """Solve Maxwell propagation and exact local carrier balance using geometry only."""
    profile = np.repeat(index,splits)
    dx = WIDTH/len(profile)
    material = Material()
    dark_density = sheet(pump)
    positive_freq = k*C
    _,_,rate = material.gain_coefficients(positive_freq)
    kernel = material.chi*material.kernel(positive_freq)
    e,h = complex(outgoing_left),-complex(outgoing_left)
    optical,matter,coherence = [],[],[]
    generated = 0.
    for location in range(len(profile)):
        baseline = profile[location]**2

        def medium(n):
            w,_ = material.population(n)
            correction = complex(w[0]@kernel)-material.anchor
            local_index = np.sqrt(baseline+correction)
            retardation = k*local_index*dx
            local_field = np.cos(retardation/2.)*e+1j*np.sin(retardation/2.)*h/local_index
            return correction,local_index,retardation,local_field,float(w[0]@rate)

        def carrier(n):
            _,_,_,local_field,exchange = medium(n)
            return RELAX*(dark_density-n)+abs(local_field)**2*exchange

        density_low, density_high = carrier(0.), carrier(dark_density)
        if density_low<0. or not np.isfinite(density_low+density_high):
            raise ValueError('Local carrier balance has no physical bracket')
        # Above the local gain band, saturation can be net absorptive and
        # generate carriers; retain the conservative bracket without clipping.
        upper = dark_density if density_high<=0. else dark_density*2.
        if carrier(upper)>0.:
            raise ValueError('Local carrier root lies beyond the configured physical domain')
        population = brentq(carrier,0.,upper,xtol=1.e-12)
        correction,local_index,retardation,local_field,_ = medium(population)
        e_gauss = (np.cos(retardation*GAUSS_X)*e
                   +1j*np.sin(retardation*GAUSS_X)*h/local_index)
        generated -= k*correction.imag*dx*float(GAUSS_W@abs(e_gauss)**2)
        optical.append(local_field)
        matter.append(population)
        coherence.append(abs(carrier(population))/(RELAX*dark_density))
        c,s = np.cos(retardation),1j*np.sin(retardation)
        e,h = c*e+s*h/local_index,s*local_index*e+c*h
    power = abs(outgoing_left)**2+float(np.real(e*h.conjugate()))
    electric,n = np.asarray(optical),np.asarray(matter)
    p_weight,q_weight,_ = material.gain_coefficients(positive_freq)
    w,occ = material.population(n)
    p = 1j*COHERENT*electric[:,None]*w*p_weight
    q = -1j*COHERENT*electric[:,None]*w*q_weight
    fe,fh = occ[...,0],occ[...,1]
    cap = np.minimum(fe*(1.-fh),fh*(1.-fe))
    return {'field':electric,'z_um':(np.arange(len(profile))+.5)*dx,'particle_over_dark':n/dark_density,
            'right_field':e,'emitted_power':power,'integrated_gain_power':generated,
            'outgoing_residual':float(abs(h-e)/max(1.e-20,abs(h)+abs(e))),
            'independent_carrier_max_residual':float(max(coherence)),
            'pauli_rotating_excess':float(max(0.,np.max(abs(p)**2-cap))),
            'pauli_all_optical_phases_excess':float(max(0.,np.max((abs(p)+abs(q))**2-cap))),
            'emitted_to_generated_relative_residual':float(abs(power-generated)/max(1.e-20,power))}


def score_inputs(index,split,claimed,pump):
    """Use submitted frequency only as an eigenvalue hypothesis. No outgoing phase fit."""
    k = float(claimed['k_rad_per_um'])
    amplitude = complex(claimed['left_outgoing'])
    if not np.isfinite(k+abs(amplitude)) or not (2*np.pi/.866 <= k <= 2*np.pi/.782 and 0.<abs(amplitude)<2.):
        raise ValueError('Expected a bright-state frequency hypothesis in the advertised finite optical band')
    checked = reconstruct(index,split,k,amplitude,pump)
    e = np.asarray(claimed['field'])
    n = np.asarray(claimed['relative_sheet_carrier'])
    return {**checked,'saved_field_relative_rms':float(np.linalg.norm(e-checked['field'])/max(1.e-20,np.linalg.norm(checked['field']))),
            'saved_carrier_abs_max_error':float(np.max(abs(n-checked['particle_over_dark']))),
            'saved_right_facet_relative_error':float(abs(complex(claimed['right_outgoing'])-checked['right_field'])
                                                     /max(1.e-20,abs(checked['right_field'])))}
