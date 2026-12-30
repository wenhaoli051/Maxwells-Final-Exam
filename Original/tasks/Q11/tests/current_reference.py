"""Numerical polarization-current radiation audit for the Q11 reference pilot."""

import numpy as np
from numpy.polynomial.legendre import leggauss


def complex_pairs(values):
    return [[float(z.real), float(z.imag)] for z in values]


def compute(spec, ridges, frequency, theta, max_order):
    period = spec['period']
    k0 = 2*np.pi*frequency
    kx = k0*np.sin(np.deg2rad(theta))
    base, height = spec['substrate']['thickness'], spec['ridges']['height']
    orders = np.arange(-max_order,max_order+1)
    q = kx + 2*np.pi/period*orders
    ky = np.lib.scimath.sqrt(k0*k0-q*q)
    substrate = np.lib.scimath.sqrt(k0*k0*spec['substrate']['epsilon']-q*q)
    bg_admittance = substrate/np.tan(substrate*base)
    layer_reflection = (1j*ky+bg_admittance)/(1j*ky-bg_admittance)
    diff = orders[:,None]-orders[None,:]
    epsilon_pieces = []
    for ridge in ridges:
        width, center = ridge['width'], ridge['center']
        density = width/period*np.sinc(diff*width/period)*np.exp(-2j*np.pi*diff*center/period)
        epsilon_pieces.append((spec['ridges']['epsilon']-1)*density)
    expansion = sum(epsilon_pieces)
    conductivity = k0*k0*(np.eye(len(orders))+expansion)-np.diag(q*q)
    eigenvalues, vectors = np.linalg.eigh(conductivity)
    k = np.lib.scimath.sqrt(eigenvalues)
    phase = k*height
    if np.min(abs(phase)) < 1e-7:
        raise ValueError('A vertical threshold needs analytic limiting values')
    diagonal = (vectors*(k/np.tan(phase))) @ vectors.conj().T
    transfer = (vectors*(k/np.sin(phase))) @ vectors.conj().T
    bottom_from_top = np.linalg.solve(np.diag(bg_admittance)+diagonal,transfer)
    top = diagonal-transfer @ bottom_from_top
    incoming = np.eye(len(orders))[max_order]
    derivative = np.diag(1j*ky)
    reflection = np.linalg.solve(derivative-top,(derivative+top)@incoming)
    top_field = reflection+incoming
    bottom_field = bottom_from_top @ top_field
    vtop, vbottom = vectors.conj().T@top_field, vectors.conj().T@bottom_field
    nodes, weights = leggauss(max(35,2*max_order+5))
    depth, weights = height*(nodes+1)/2, height*weights/2
    basis = (vbottom*np.sin((height-depth[:,None])*k) + vtop*np.sin(depth[:,None]*k))/np.sin(phase)
    interior = basis @ vectors.T
    volumes = [interior @ piece.T for piece in epsilon_pieces]
    greens = (-k0*k0/(2j*ky)) * (np.exp(1j*(height-depth[:,None])*ky) +
                layer_reflection*np.exp(1j*(height+depth[:,None])*ky))
    induced = np.array([np.sum(weights[:,None]*volume*greens,axis=0) for volume in volumes])
    direct = incoming*layer_reflection*np.exp(2j*ky*height)
    radiation_error = float(np.max(abs(direct+induced.sum(axis=0)-reflection)))
    # Normalized to the downward reference field at the same observation plane.
    yref = spec['reference_y']
    relative = np.exp(1j*(ky+ky[max_order])*(yref-base-height))
    propagated = np.flatnonzero(ky.imag==0)
    audited = [max_order+m for m in (-3,-2,-1,0,1,2,3)]
    work = [float(np.sum(weights*np.real(np.sum(interior.conj()*(-1j*v),axis=1)))) for v in volumes]
    current_norm = float(sum(np.sum(weights[:,None]*abs(volume)**2) for volume in volumes))
    # Bloch phase retained, E in source-at-ridge-top normalization, scaled J=-i Δε E.
    currents = np.array([np.sum(weights[:, None]*(-1j*volume),axis=0) for volume in volumes])
    near_height = 0.39
    near = reflection*np.exp(1j*ky*(near_height-base-height))
    prop_only_error = float(np.linalg.norm(near[ky.imag>0])/np.linalg.norm(near))
    return {'orders': orders[propagated].tolist(), 'complex_far': complex_pairs((reflection*relative)[propagated]),
            'decomposition_degrees': orders[audited].tolist(),
            'background': complex_pairs((direct*relative)[audited]),
            'current_radiation': [complex_pairs((row*relative)[audited]) for row in induced],
            'mean_currents': [complex_pairs(row[audited]) for row in currents],
            'near_field': complex_pairs(near[audited]), 'near_height':near_height,
            'max_integral_identity_residual': radiation_error,
            'ridge_real_work':work,'current_norm':current_norm, 'prop_only_error':prop_only_error}

