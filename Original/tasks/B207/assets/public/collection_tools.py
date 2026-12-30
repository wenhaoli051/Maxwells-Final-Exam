"""Known calibrated optical collector operating on caller-supplied Jones arrays.

It has no13-parameter film/profile solver, inverse, generator or observations.
"""
import numpy as np
from optics_math import MUELLER_WEIGHTS, stokes

Z, WZ = np.polynomial.legendre.leggauss(7)
T, WT = np.polynomial.legendre.leggauss(24)
T, WT = T*.8, WT*.8


def reference_eta(phases):
    flat = np.sinc(T/(2*np.pi))**2/(2*np.pi)
    return np.sum(WT*flat)+.75*np.sum(WT*flat*np.cos(T))*np.cos(phases)


def spectral_settings(exposure, relay):
    wave, angle, azimuth, center, half = exposure
    u = np.array([-64, -41, -21, 0, 21, 41, 64])/64
    actual = center+np.cos(np.deg2rad(azimuth-relay[0]))*(relay[1]*u+relay[2]*u*u)
    return np.column_stack([wave+64*u, np.full(7, angle), np.full(7, azimuth), actual, np.full(7, half)])


def slit_samples(center, half, breakpoints=()):
    """Generic interval quadrature. weights integrate dxi;sumweights=2.

    Caller supplies any material boundaries, computes material/domain identity,
    thickness and its own Jones matrices. No specimen geometry is known here.
    """
    cuts = sorted(set([center-half, center, center+half]+[float(x) for x in breakpoints if center-half < x < center+half]))
    xx, ww, mode = [], [], []
    for lo, hi in zip(cuts[:-1], cuts[1:]):
        if hi-lo <= 1e-13: continue
        xx.extend((lo+hi)/2+(hi-lo)/2*Z)
        ww.extend((hi-lo)/(2*half)*WZ)
        mode.extend([0 if (lo+hi)/2 < center else 1]*7)
    x = np.asarray(xx)
    return x, (x-center)/half, np.asarray(ww), np.asarray(mode)


def collected_mueller(jones_top, thickness_nm, xi, weights, source_mode,
                      wavelength_nm, incidence_deg, source_phase_rad):
    """Absolute unit-incident-power Mueller for one known collector setting."""
    j = np.asarray(jones_top); d = np.asarray(thickness_nm)
    mode = np.asarray(source_mode)
    kz = 2*np.pi/wavelength_nm*np.cos(np.deg2rad(incidence_deg))
    plane = np.exp(-2j*kz*(d-525.))
    fourier = np.exp(-1j*T[:, None]*np.asarray(xi)[None, :])*plane[None, :]*np.asarray(weights)[None, :]/np.sqrt(2*np.pi)
    D = np.stack([np.einsum('tx,xij->tij', fourier[:, mode == a], j[mode == a]) for a in (0, 1)], axis=1)
    gamma = np.array([[.5, .375*np.exp(1j*source_phase_rad)], [.375*np.exp(-1j*source_phase_rad), .5]])
    tensor = np.einsum('t,ab,tajk,tbil->jkil', WT, gamma, D, D.conj(), optimize=True)
    return np.einsum('abjkil,jkil->ab', MUELLER_WEIGHTS, tensor).real


def selected_port(raw_mueller, input_angles, analyzer_angles, source_phase_rad):
    raw = .5*np.einsum('a,ab,b->', stokes(analyzer_angles), raw_mueller, stokes(input_angles))
    return raw/reference_eta(source_phase_rad), raw


def incoherent_mueller(jones_top, weights):
    """Uniform-slit average from supplied samples;weights integrate dxi."""
    j = np.asarray(jones_top)
    tensor = np.einsum('x,xjk,xil->jkil', np.asarray(weights)/2, j, j.conj(), optimize=True)
    raw = np.einsum('abjkil,jkil->ab', MUELLER_WEIGHTS, tensor).real
    return raw/raw[0, 0], raw[0, 0]
