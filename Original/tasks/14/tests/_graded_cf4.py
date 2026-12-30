"""Private numerical correction only: CF4 ordered-depth propagation.

The frozen midpoint author source is a checked dependency, never modified.
Old two-zone and background branches delegate byte-for-byte to its class.
This file is not an agent-visible new-material forward.
"""
import hashlib
import importlib.util
from pathlib import Path
import numpy as np
from scipy.linalg import expm

HERE = Path(__file__).resolve().parent
BASE = HERE/'_maxwell_base.py'
BASE_SHA256 = '8b2c3677a0abd5ba1c30afbbaf39eb0d3de506adaa03b7cb0c74b1dc906b3b48'
if hashlib.sha256(BASE.read_bytes()).hexdigest() != BASE_SHA256:
    raise RuntimeError('Frozen original numerical dependency changed')
spec = importlib.util.spec_from_file_location('b207_original_midpoint_basis_frozen', BASE)
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
StopProbe = base.StopProbe
boundary = base.boundary
independent_continuous_transfer = base.independent_continuous_transfer


def coefficients():
    root3 = 3**.5
    return (3-2*root3)/12, (3+2*root3)/12, root3/6


class CF4Instrument(base.PrivateInstrument):
    def local(self, p, local, label, axes, x, rows, family='graded', ndepth=16,
              independent=False, return_transfer=False):
        if family != 'graded' or local is None:
            return super().local(p, local, label, axes, x, rows, family,
                                 ndepth, independent, return_transfer)
        self.budget.check()
        wave, angle, azimuth = np.asarray(axes).T
        x, rows = np.asarray(x), np.asarray(rows, int)
        d = p[0]+p[1]*x+p[2]*x*x+local[0]
        a1, a2, delta = coefficients()
        h = 1/ndepth
        mid = (np.arange(ndepth)+.5)*h
        early, late = mid-delta*h, mid+delta*h
        b11, b21 = base.tensor_components(p, local, early)
        b12, b22 = base.tensor_components(p, local, late)
        generator = base.generator_curl if independent else base.generator_closed
        A1 = generator(wave[None, :], angle[None, :], azimuth[None, :], p[3], b11[:, None], b21[:, None])
        A2 = generator(wave[None, :], angle[None, :], azimuth[None, :], p[3], b12[:, None], b22[:, None])
        # Right exponential is early-weighted; left exponential is late-weighted.
        # B(u)=i*k0*d*A(u). Its common scalar is included in phase below.
        mixtures = (a2*A1+a1*A2, a1*A1+a2*A2)
        eigensystems = []
        for matrix in mixtures:
            values, vectors = np.linalg.eig(matrix)
            eigensystems.append((values, vectors, np.linalg.inv(vectors), np.linalg.cond(vectors)))
        total = np.broadcast_to(np.eye(4, dtype=complex), (len(x), 4, 4)).copy()
        phase = 2j*np.pi*d*h/wave[rows]
        for segment in range(ndepth):
            self.budget.check()
            for which in (0, 1):
                values, vectors, inverses, condition = eigensystems[which]
                basis = vectors[segment, rows]
                step = (basis*np.exp(phase[:, None]*values[segment, rows])[:, None, :])@inverses[segment, rows]
                for j in np.flatnonzero(condition[segment, rows] > 1e8):
                    step[j] = expm(phase[j]*mixtures[which][segment, rows[j]])
                if not np.isfinite(step).all():
                    raise FloatingPointError('CF4 nonfinite exponential')
                total = step@total
                self.budget.counters['local_4x4_segment_products'] += len(x)
                self.budget.counters['CF4_exponential_point_evaluations'] += len(x)
        reflection, transmission, basis = boundary(total, wave[rows], angle[rows])
        if return_transfer:
            return reflection, transmission, basis, total
        return reflection
