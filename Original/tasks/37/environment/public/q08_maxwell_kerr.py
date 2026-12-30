"""Public generic Maxwell operations. Supply your own geometry and model; no author design or search driver."""
import argparse, json, platform, time, hashlib
from pathlib import Path
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu, eigs

class Budget:

    def __init__(self, maxcalls, seconds):
        self.count = 0
        self.limit = maxcalls
        self.seconds = seconds
        self.start = time.monotonic()

    def tick(self):
        if self.count >= self.limit or time.monotonic() - self.start > self.seconds:
            raise RuntimeError('scientific_budget_exhausted')
        self.count += 1

def cellfraction(x, h, a, b):
    return np.clip((np.minimum(x + h / 2, b) - np.maximum(x - h / 2, a)) / h, 0, 1)

class Grating:

    def port(self, k):
        beta = np.sqrt(k * k - self.cutoff + 0j)
        for j in range(len(beta)):
            if k.real * k.real < self.cutoff[j]:
                if beta[j].imag < 0:
                    beta[j] *= -1
            elif beta[j].real < 0:
                beta[j] *= -1
        qz = 2 * np.arcsin(0.5 * self.dz * beta)
        lam = np.exp(1j * qz)
        return (qz, lam)

    def operator(self, k):
        qz, lam = self.port(complex(k))
        T = self.Q * lam @ self.Q.conj().T / self.dz ** 2
        ix = np.r_[self.bottom, self.top]
        rr = np.r_[np.repeat(self.bottom, self.n), np.repeat(self.top, self.n)]
        cc = np.r_[np.tile(self.bottom, self.n), np.tile(self.top, self.n)]
        sigma = sparse.coo_matrix((np.r_[T.ravel(), T.ravel()], (rr, cc)), shape=(self.N, self.N)).tocsc()
        A = self.L - sparse.diags(k * k * self.eps) - sigma
        rhs = np.zeros((self.N, 2), complex)
        incoming = self.Q[:, 0] * np.sqrt(self.n)
        rhs[self.top, 0] = incoming * (1 / lam[0] - lam[0]) / self.dz ** 2
        rhs[self.bottom, 1] = incoming * (1 / lam[0] - lam[0]) / self.dz ** 2
        return (A, rhs, qz)

    def power(self, k, u, amplitude, from_top=True):
        qz, _ = self.port(complex(k))
        flux = self.dy * np.maximum(np.real(np.sin(qz) / self.dz), 0) / (2 * k)
        input_power = flux[0] * self.n * abs(amplitude) ** 2
        at = self.Q.conj().T @ u[self.top]
        ab = self.Q.conj().T @ u[self.bottom]
        if from_top:
            at[0] -= amplitude * np.sqrt(self.n)
        else:
            ab[0] -= amplitude * np.sqrt(self.n)
        pp = np.r_[flux * abs(at) ** 2, flux * abs(ab) ** 2]
        return {'top_power': float(np.sum(pp[:self.n]) / input_power), 'bottom_power': float(np.sum(pp[self.n:]) / input_power), 'power_error': float(abs(np.sum(pp) / input_power - 1)), 'all_port_powers': pp / input_power, 'open_orders_each_side': int(np.count_nonzero(flux > 1e-12)), 'input_power_dimensionless': float(input_power)}

    def linear(self, k, budget):
        budget.tick()
        A, rhs, qz = self.operator(k)
        u = splu(A).solve(rhs)
        res = float(np.linalg.norm(A @ u - rhs) / np.linalg.norm(rhs))
        return (u, res)

    def norm(self, v):
        energy = float(np.sum(self.eps * abs(v) ** 2 * self.weights))
        return v / np.sqrt(energy)

    def pole(self, seed, budget):
        k = complex(seed)
        M = sparse.diags(self.eps)
        history = []
        v = None
        for it in range(24):
            budget.tick()
            A, _, _ = self.operator(k)
            vals, vs = eigs(A + sparse.diags(k * k * self.eps), M=M, k=4, sigma=k * k, tol=2e-10, maxiter=1000)
            roots = np.sqrt(vals)
            roots = np.where(roots.real < 0, -roots, roots)
            j = int(np.argmin(abs(roots - k)))
            kn = roots[j]
            v = vs[:, j]
            history.append([float(kn.real), float(kn.imag)])
            if abs(kn - k) < 2e-10:
                k = kn
                break
            k = 0.35 * k + 0.65 * kn
        A, _, _ = self.operator(k)
        res = float(np.linalg.norm(A @ v) / max(np.linalg.norm(self.L @ v), 1e-30))
        v = self.norm(v)
        v *= np.exp(-1j * np.angle(v[np.argmax(abs(v))]))
        return (k, v, res, history)

    def newton(self, k, amplitude, initial, budget, tol=2e-08):
        A, rhs, _ = self.operator(k)
        b = amplitude * rhs[:, 0]
        u = initial.copy()
        scale = max(np.linalg.norm(b), 1e-30)
        hist = []

        def residual(x):
            return A @ x - k * k * self.chi * abs(x) ** 2 * x - b
        for it in range(32):
            F = residual(u)
            r = float(np.linalg.norm(F) / scale)
            hist.append(r)
            if r < tol:
                return (u, True, hist)
            xr, xi = (u.real, u.imag)
            g = k * k * self.chi
            J = sparse.bmat([[A.real - sparse.diags(g * (3 * xr * xr + xi * xi)), -A.imag - sparse.diags(2 * g * xr * xi)], [A.imag - sparse.diags(2 * g * xr * xi), A.real - sparse.diags(g * (xr * xr + 3 * xi * xi))]], format='csc')
            budget.tick()
            step = splu(J).solve(-np.r_[F.real, F.imag])
            du = step[:self.N] + 1j * step[self.N:]
            accepted = False
            for fraction in [1.0, 0.5, 0.25, 0.125, 0.0625, 0.03125, 0.015625, 0.0078125]:
                trial = u + fraction * du
                if np.linalg.norm(residual(trial)) < np.linalg.norm(F):
                    u = trial
                    accepted = True
                    break
            if not accepted:
                return (u, False, hist)
        return (u, False, hist)
