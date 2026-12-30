"""Public generic Maxwell operations. Supply your own geometry and model; no author design or search driver."""
GEOMETRY_KEYS = ('epsilon', 'radius', 'thickness', 'spacer', 'backing')
import argparse, json, platform, time, hashlib
from pathlib import Path
import numpy as np
from scipy.linalg import eig, solve
from scipy.special import j1
from scipy.optimize import minimize_scalar

class Budget:

    def __init__(self, n, seconds):
        self.count = 0
        self.limit = n
        self.seconds = seconds
        self.start = time.monotonic()

    def tick(self):
        if self.count >= self.limit or time.monotonic() - self.start > self.seconds:
            raise RuntimeError('numerical_budget_exhausted')
        self.count += 1

def validate(g):
    if set(g) != set(GEOMETRY_KEYS) or not all((np.isfinite(v) for v in g.values())):
        raise ValueError('geometry_schema')
    if not (8 <= g['epsilon'] <= 14 and 0.07 <= g['radius'] <= 0.2 and (0.35 <= g['thickness'] <= 0.7) and (0.1 <= g['spacer'] <= 2.3) and (0.03 <= g['backing'] <= 0.15)):
        raise ValueError('geometry_bounds')

class RCWA:

    def __init__(self, g, m):
        validate(g)
        self.g = g
        self.m = m
        self.orders = np.array([(x, y) for x in range(-m, m + 1) for y in range(-m, m + 1)])
        self.N = N = len(self.orders)
        self.zero = int(np.flatnonzero(np.all(self.orders == 0, axis=1))[0])
        self.I = np.eye(N)
        self.Z = np.zeros((N, N))
        dg = self.orders[:, None, :] - self.orders[None, :, :]
        norm = 2 * np.pi * np.linalg.norm(dg, axis=2) * g['radius']
        hole = np.full(norm.shape, np.pi * g['radius'] ** 2)
        nonzero = norm > 0
        hole[nonzero] *= 2 * j1(norm[nonzero]) / norm[nonzero]
        self.epsilon = g['epsilon'] * self.I + (1 - g['epsilon']) * hole
        self.inverse = np.linalg.inv(self.epsilon)

    def matrices(self, f, kx, ky, eps, epsinv):
        k = 2 * np.pi * f
        Kx = np.diag(2 * np.pi * (self.orders[:, 0] + kx))
        Ky = np.diag(2 * np.pi * (self.orders[:, 1] + ky))
        B = np.block([[Kx @ epsinv @ Ky / k, k * self.I - Kx @ epsinv @ Kx / k], [Ky @ epsinv @ Ky / k - k * self.I, -Ky @ epsinv @ Kx / k]])
        C = np.block([[-Kx @ Ky / k, Kx @ Kx / k - k * eps], [k * eps - Ky @ Ky / k, Ky @ Kx / k]])
        return (B, C)

    def modes(self, f, kx, ky, uniform=None):
        if uniform is None:
            B, C = self.matrices(f, kx, ky, self.epsilon, self.inverse)
            w, E = eig(B @ C, check_finite=False)
            q = np.sqrt(w + 0j)
            q = np.where((q.imag < -1e-10) | (abs(q.imag) <= 1e-10) & (q.real < 0), -q, q)
            H = C @ E / q[None, :]
        else:
            eps = uniform * self.I
            B, C = self.matrices(f, kx, ky, eps, self.I / uniform)
            qa = np.sqrt((2 * np.pi * f) ** 2 * uniform - (2 * np.pi * (self.orders[:, 0] + kx)) ** 2 - (2 * np.pi * (self.orders[:, 1] + ky)) ** 2 + 0j)
            qa = np.where((qa.imag < -1e-10) | (abs(qa.imag) <= 1e-10) & (qa.real < 0), -qa, qa)
            q = np.r_[qa, qa]
            E = np.eye(2 * self.N)
            H = C / q[None, :]
        return (q, np.vstack([E, H]), np.vstack([E, -H]))

    @staticmethod
    def interface(a, b):
        T = solve(np.column_stack([a[2], -b[1]]), np.column_stack([-a[1], b[2]]), assume_a='gen', check_finite=False)
        return T

    @staticmethod
    def propagate(q, d):
        D = np.diag(np.exp(1j * q * d))
        Z = np.zeros_like(D)
        return np.block([[Z, D], [D, Z]])

    @staticmethod
    def cascade(A, B):
        n = A.shape[0] // 2
        a, b, c, d = (A[:n, :n], A[:n, n:], A[n:, :n], A[n:, n:])
        e, f, g, h = (B[:n, :n], B[:n, n:], B[n:, :n], B[n:, n:])
        z = solve(np.eye(n) - e @ d, np.column_stack([e @ c, f]), check_finite=False)
        x, y = (z[:, :n], z[:, n:])
        return np.block([[a + b @ x, b @ y], [g @ (c + d @ x), h + g @ d @ y]])

    def scattering(self, f, kx, ky, budget):
        budget.tick()
        air = self.modes(f, kx, ky, 1.0)
        slab = self.modes(f, kx, ky)
        glass = self.modes(f, kx, ky, self.g['epsilon'])
        stack = self.interface(air, slab)
        stack = self.cascade(stack, self.propagate(slab[0], self.g['thickness']))
        stack = self.cascade(stack, self.interface(slab, air))
        stack = self.cascade(stack, self.propagate(air[0], self.g['spacer']))
        stack = self.cascade(stack, self.interface(air, glass))
        stack = self.cascade(stack, self.propagate(glass[0], self.g['backing']))
        stack = self.cascade(stack, self.interface(glass, air))
        phi = np.arctan2(ky, kx) if kx * kx + ky * ky > 0 else 0.0
        ct = np.sqrt(1 - (kx * kx + ky * ky) / (f * f))
        P = np.array([[-np.sin(phi), ct * np.cos(phi)], [np.cos(phi), ct * np.sin(phi)]])
        inc = np.zeros((2 * self.N, 2), complex)
        iz = [self.zero, self.zero + self.N]
        inc[iz] = P
        r = stack[:2 * self.N, :2 * self.N] @ inc
        t = stack[2 * self.N:, :2 * self.N] @ inc
        T = solve(P, t[iz])
        R = solve(P, r[iz])

        def flux(E, sign=1):
            H = air[1][2 * self.N:] @ E
            return 0.5 * np.real(np.sum(E[:self.N] * H[self.N:].conj() - E[self.N:] * H[:self.N].conj(), axis=0))
        incident = flux(inc)
        rp = flux(r) / incident
        tp = flux(t) / incident
        count = int(np.sum(f * f > (self.orders[:, 0] + kx) ** 2 + (self.orders[:, 1] + ky) ** 2))
        return {'T': T, 'R': R, 'reflection': rp, 'transmission': tp, 'power_error': float(np.max(abs(rp + tp - 1))), 'propagating_orders_per_side': count}
