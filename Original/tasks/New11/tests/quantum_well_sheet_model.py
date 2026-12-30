"""Physical-unit envelope-independent linear QW response with explicit unknown overlap."""

import numpy as np
from scipy.constants import Boltzmann, elementary_charge, electron_mass, epsilon_0, hbar, speed_of_light
from scipy.special import expit, roots_legendre


GAP_EV = 1.4643
DIPOLE = elementary_charge * .5e-9
ELECTRON_EFFECTIVE_MASS = .063 * electron_mass
HOLE_EFFECTIVE_MASS = .51 * electron_mass
REDUCED_MASS = 1. / (1. / ELECTRON_EFFECTIVE_MASS + 1. / HOLE_EFFECTIVE_MASS)
POLARIZATION_DEPHASING = 12.e12
CARRIER_RECOMBINATION = .1e9
THERMAL_REFERENCE_K = 300.


def steady_unsaturated_sheet_density(current_a_cm2, injection_efficiency):
    if (not np.isfinite(current_a_cm2) or current_a_cm2 < 0
            or not 0 < injection_efficiency <= 1.):
        raise ValueError("A finite injected current and independently declared efficiency are required.")
    return 1.e4 * current_a_cm2 * injection_efficiency / (elementary_charge * CARRIER_RECOMBINATION)


def quasi_fermi_levels(sheet_density_m2, temperature_k=THERMAL_REFERENCE_K):
    if not np.isfinite(sheet_density_m2) or sheet_density_m2 < 0 or not np.isfinite(temperature_k) or temperature_k <= 0:
        raise ValueError("Expected finite nonnegative sheet density and positive temperature.")
    if sheet_density_m2 == 0:
        return np.full(2, -np.inf)
    masses = np.array([ELECTRON_EFFECTIVE_MASS, HOLE_EFFECTIVE_MASS])
    thermal = Boltzmann * temperature_k
    dos = masses / (np.pi * hbar * hbar)  # 2D, including two spin states.
    x = sheet_density_m2 / (dos * thermal)
    return thermal * (x + np.log(-np.expm1(-x))) / elementary_charge


def quadrature(energy_edges_ev, nodes):
    if not isinstance(nodes, int) or nodes < 2:
        raise ValueError("Expected a positive integer quadrature count.")
    edges = np.array(energy_edges_ev, dtype=float)
    if (edges.ndim != 1 or len(edges) < 2 or edges[0] != 0
            or not np.isfinite(edges).all() or np.any(np.diff(edges) <= 0)):
        raise ValueError("Provide an increasing transition-energy mesh beginning at the band edge.")
    abscissa, weights = roots_legendre(nodes)
    half_width = .5 * np.diff(edges)
    centers = .5 * (edges[1:] + edges[:-1])
    return (centers[:, None] + half_width[:, None] * abscissa).ravel(), (half_width[:, None] * weights).ravel()


def susceptibility_sheet(omega, sheet_density_m2, energy_ev, weights_ev, reference_omega,
                         temperature_k=THERMAL_REFERENCE_K):
    """ε correction times equivalent thickness, in metres, for exp(-iωt).

    Includes the counter-rotating linear term and subtracts the real
    zero-carrier response at a chosen reference for the background index.
    Optical gain corresponds to negative Im(χ) on the real-ω axis.
    """
    omega = np.asarray(omega, dtype=complex)
    energy_ev, weights_ev = np.asarray(energy_ev), np.asarray(weights_ev)
    if (energy_ev.ndim != 1 or energy_ev.shape != weights_ev.shape or not np.isfinite(omega).all()
            or not np.isfinite(reference_omega) or np.any(energy_ev <= 0) or np.any(weights_ev <= 0)):
        raise ValueError("Expected finite angular frequencies and positive 2D quadrature weights.")
    mu = quasi_fermi_levels(sheet_density_m2, temperature_k)
    thermal_ev = Boltzmann * temperature_k / elementary_charge
    electron_energy = energy_ev * REDUCED_MASS / ELECTRON_EFFECTIVE_MASS
    hole_energy = energy_ev * REDUCED_MASS / HOLE_EFFECTIVE_MASS
    available = 1. - expit((mu[0] - electron_energy)/thermal_ev) - expit((mu[1] - hole_energy)/thermal_ev)
    transition = elementary_charge * (GAP_EV + energy_ev) / hbar
    dos_per_ev = REDUCED_MASS * elementary_charge / (np.pi * hbar * hbar)

    def kernel(w):
        w = np.asarray(w)[..., None]
        return (1. / (transition - w - 1j*POLARIZATION_DEPHASING)
                + 1. / (transition + w + 1j*POLARIZATION_DEPHASING))

    prefactor = DIPOLE*DIPOLE*dos_per_ev/(epsilon_0*hbar)
    return prefactor * ((kernel(omega)*(weights_ev*available)).sum(axis=-1)
                        - (kernel(reference_omega)*weights_ev).sum(axis=-1).real)


def homogeneous_passive_facet_gain_target(index, length_m):
    if not np.isfinite(index) or index<=1 or not np.isfinite(length_m) or length_m<=0:
        raise ValueError("Expected a finite dielectric slab in air.")
    reflectivity = ((index - 1.)/(index + 1.))**2
    return np.log(1./reflectivity) / length_m


def effective_thickness_at_declared_threshold(omega, sheet_chi, bulk_index, target_intensity_gain_per_m):
    """One fit for a declared efficiency and a weak modal gain correction."""
    if (not np.isfinite(omega) or omega<=0 or not np.isfinite(sheet_chi) or sheet_chi.imag>=0
            or bulk_index<=1 or target_intensity_gain_per_m<=0):
        raise ValueError("Expected physical frequency and net material gain at threshold.")
    return -omega*sheet_chi.imag/(speed_of_light*bulk_index*target_intensity_gain_per_m)
