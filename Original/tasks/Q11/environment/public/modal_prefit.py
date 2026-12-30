"""Fourier modal matching for fast Q11 geometry prefit."""

import numpy as np


def diffraction_orders(period, frequency, angle_deg):
    kx = frequency * np.sin(np.deg2rad(angle_deg))
    lower = int(np.ceil((-frequency - kx) * period))
    upper = int(np.floor((frequency - kx) * period))
    orders = np.arange(lower, upper + 1)
    transverse = kx + orders / period
    return kx, orders, np.sqrt(frequency**2 - transverse**2)


def modal_reflection(spec, centers, widths, frequency=1.0, angle_deg=7.0, modes=20):
    period = spec["period"]
    kx, propagating, ky_air = diffraction_orders(period, frequency, angle_deg)
    orders = np.arange(-modes, modes + 1)
    difference = orders[:, None] - orders[None, :]
    dielectric = np.eye(len(orders), dtype=complex)
    contrast = spec["ridges"]["epsilon"] - 1
    for center, width in zip(centers, widths, strict=True):
        dielectric += contrast * width / period * np.sinc(difference * width / period) * np.exp(
            -2j * np.pi * difference * center / period)
    transverse = 2 * np.pi * (kx + orders / period)
    k0 = 2 * np.pi * frequency
    air = np.lib.scimath.sqrt(k0**2 - transverse**2)
    substrate = np.lib.scimath.sqrt(k0**2 * spec["substrate"]["epsilon"] - transverse**2)
    propagation, vectors = np.linalg.eigh(k0**2 * dielectric - np.diag(transverse**2))
    longitudinal = np.lib.scimath.sqrt(propagation)
    base, height = spec["substrate"]["thickness"], spec["ridges"]["height"]
    admittance = np.diag(substrate / np.tan(substrate * base))
    phase = longitudinal * height
    near_zero = np.abs(phase) < 1e-7
    cot = np.empty_like(longitudinal)
    csc = np.empty_like(longitudinal)
    cot[near_zero] = csc[near_zero] = 1 / height
    cot[~near_zero] = longitudinal[~near_zero] / np.tan(phase[~near_zero])
    csc[~near_zero] = longitudinal[~near_zero] / np.sin(phase[~near_zero])
    diagonal = (vectors * cot) @ vectors.conj().T
    transfer = (vectors * csc) @ vectors.conj().T
    top = diagonal - transfer @ np.linalg.solve(admittance + diagonal, transfer)
    incoming = np.zeros(len(orders))
    incoming[modes] = 1
    derivative = np.diag(1j * air)
    reflection = np.linalg.solve(derivative - top, (derivative + top) @ incoming)
    plane = spec["reference_y"] - base - height
    reduced = reflection[modes + propagating] * np.exp(1j * (air[modes] + air[modes + propagating]) * plane)
    powers = np.abs(reduced)**2 * ky_air / np.sqrt(frequency**2 - kx**2)
    return propagating, reduced, powers
