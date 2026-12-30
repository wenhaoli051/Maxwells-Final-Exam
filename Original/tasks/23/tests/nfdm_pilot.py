"""Joint continuous and discrete scattering alphabet with independent NLSE propagation."""

import json
import sys
from pathlib import Path
from time import monotonic

import numpy as np
from scipy.optimize import root


WINDOW = 48.0
LENGTH = .62
SPANS = 4
LAMBDA0 = .35j
PROBES = np.linspace(-.70, .70, 25)
SYMBOLS = np.exp(1j * (.25 + np.arange(4)) * np.pi / 2)


def jost(q, t0, dt, spectral_parameter, save=False):
    lam = np.atleast_1d(spectral_parameter).astype(complex)
    left = np.array([np.exp(-1j * lam * t0), np.zeros_like(lam)])
    right = np.array([np.zeros_like(lam), np.exp(1j * lam * (t0 + len(q) * dt))])
    states_left = [left] if save else None
    states_right = [right] if save else None
    lt = np.sqrt(lam[None, :]**2 + abs(q[:, None])**2)
    co = np.cos(dt * lt)
    si = dt * np.sinc(dt * lt / np.pi)

    def step(value, index, direction):
        u, v = value
        a, b = co[index], direction * si[index]
        return np.array([a * u + b * (-1j * lam * u + q[index] * v),
                         a * v + b * (-np.conj(q[index]) * u + 1j * lam * v)])

    count = len(q) if save else len(q) // 2
    for i in range(count):
        left = step(left, i, 1)
        right = step(right, len(q) - 1 - i, -1)
        if save:
            states_left.append(left)
            states_right.append(right)
    if save:
        return np.stack(states_left), np.stack(states_right[::-1])
    # Match the analytically normalized left/right waves at the central slice.
    a = left[0] * right[1] - left[1] * right[0]
    b = right[0].conj() * left[0] + right[1].conj() * left[1]
    b /= np.sum(abs(right)**2, axis=0)
    return a, b




def continuous(q, t0, dt):
    lam = PROBES.astype(complex)
    u = np.exp(-1j * lam * t0)
    v = np.zeros_like(lam)
    k = np.sqrt(lam[None, :]**2 + abs(q[:, None])**2)
    c, s = np.cos(dt * k), dt * np.sinc(dt * k / np.pi)
    for field, cos, sin in zip(q, c, s, strict=True):
        u, v = (cos * u + sin * (-1j * lam * u + field * v),
                cos * v + sin * (-field.conj() * u + 1j * lam * v))
    end = t0 + len(q) * dt
    return u * np.exp(1j * lam * end), v * np.exp(-1j * lam * end)




def propagate(q, dt, stages, noise_seed=None):
    # q_z = i(q_tt + 2|q|² q) - alpha q/2
    k = 2 * np.pi * np.fft.fftfreq(len(q), dt)
    dz = LENGTH / (SPANS * stages)
    linear = np.exp(-.5j * k**2 * dz)
    noisy = noise_seed is not None
    alpha = 1.84 if noisy else 0.
    attenuation = np.exp(-.25 * alpha * dz)
    rng = np.random.default_rng(noise_seed)
    for _ in range(SPANS):
        for _ in range(stages):
            q = np.fft.ifft(np.fft.fft(q) * linear) * attenuation
            q *= np.exp(2j * dz * abs(q)**2)
            q = np.fft.ifft(np.fft.fft(q) * linear) * attenuation
        if noisy:
            q *= np.exp(.5 * alpha * dz * stages)
            q += .006 * (rng.normal(size=len(q)) + 1j * rng.normal(size=len(q))) / np.sqrt(2)
    return q










