"""Private trusted author forward, never copied into agent-visible modules.

The old family remains an exact two-zone model. The new family has the same
13 real coordinates, with coordinate6 being total depth twist in radians.
No inverse, truth or cached specimen is contained in this module.
"""
import numpy as np
from scipy.linalg import expm
from scipy.integrate import solve_ivp


class StopProbe(RuntimeError):
    pass


def generator_closed(wave, angle, azimuth, dn, b1, b2):
    wave, angle, azimuth, b1, b2 = np.broadcast_arrays(wave, angle, azimuth, b1, b2)
    n = 1.72 + .095*((600/wave)**2-1) + dn + .010j
    q = np.sin(np.deg2rad(angle))
    phi = 2*np.deg2rad(azimuth)
    along = b1*np.cos(phi)+b2*np.sin(phi)
    across = b2*np.cos(phi)-b1*np.sin(phi)
    eps = n*n
    a = np.zeros(wave.shape+(4, 4), complex)
    a[..., 0, 3] = 1-q*q/eps
    a[..., 1, 2] = -1
    a[..., 2, 0] = -across
    a[..., 2, 1] = q*q-(eps-along)
    a[..., 3, 0] = eps+along
    a[..., 3, 1] = across
    return a


def generator_curl(wave, angle, azimuth, dn, b1, b2):
    """Independent basis-vector curl construction, not closed coefficient copy."""
    wave, angle, azimuth, b1, b2 = np.broadcast_arrays(wave, angle, azimuth, b1, b2)
    n = 1.72 + .095*((600/wave)**2-1) + dn + .010j
    q = np.sin(np.deg2rad(angle))
    phi = np.deg2rad(azimuth)
    rot = np.zeros(wave.shape+(2, 2))
    rot[..., 0, 0] = rot[..., 1, 1] = np.cos(phi)
    rot[..., 0, 1] = np.sin(phi)
    rot[..., 1, 0] = -np.sin(phi)
    material = np.zeros(wave.shape+(2, 2), complex)
    material[..., 0, 0] = n*n+b1
    material[..., 1, 1] = n*n-b1
    material[..., 0, 1] = material[..., 1, 0] = b2
    eps = rot @ material @ np.swapaxes(rot, -1, -2)
    columns = []
    for ex, ey, hx, hy in np.eye(4):
        ez = -q*hy/(n*n)
        hz = q*ey
        dx = eps[..., 0, 0]*ex+eps[..., 0, 1]*ey
        dy = eps[..., 1, 0]*ex+eps[..., 1, 1]*ey
        columns.append(np.stack([hy+q*ez, -hx*np.ones_like(q), q*hz-dy, dx], axis=-1))
    return np.stack(columns, axis=-1)


def fields(index, q, direction):
    index, q = np.broadcast_arrays(index, q)
    cosine = np.sqrt(1-(q/index)**2+0j)
    f = np.zeros(q.shape+(4, 2), complex)
    f[..., 0, 0] = cosine
    f[..., 1, 1] = 1
    f[..., 2, 1] = -direction*index*cosine
    f[..., 3, 0] = direction*index
    return f


def boundary(transfer, wave, angle):
    q = np.sin(np.deg2rad(angle))
    ns = 1.53+.018*((600/np.asarray(wave))**2-1)
    inc, ref, trans = fields(1, q, 1), fields(1, q, -1), fields(ns, q, 1)
    lhs = np.concatenate([transfer@ref, -trans], axis=-1)
    sol = np.linalg.solve(lhs, -(transfer@inc))
    return sol[..., :2, :], sol[..., 2:, :], trans


def tensor_components(p, local, u):
    """R(tau*u) S(a,b) R^T: its (b1,b2) vector rotates by2tau*u."""
    if local is None:
        return np.full_like(np.asarray(u), p[4]), np.full_like(np.asarray(u), p[5])
    t = 2*p[6]*np.asarray(u)
    return (p[4]+local[1]*np.cos(t)-local[2]*np.sin(t),
            p[5]+local[1]*np.sin(t)+local[2]*np.cos(t))


class PrivateInstrument:
    def __init__(self, budget, mueller_weights):
        self.budget = budget
        self.weights = mueller_weights
        self.z, self.wz = np.polynomial.legendre.leggauss(7)
        self.t, self.wt = np.polynomial.legendre.leggauss(24)
        self.t *= .8
        self.wt *= .8
        flat = np.sinc(self.t/(2*np.pi))**2/(2*np.pi)
        self.C = float(np.sum(self.wt*flat))
        self.X = float(np.sum(self.wt*flat*np.cos(self.t)))

    def eta(self, phases):
        return self.C+.75*self.X*np.cos(phases)

    def _segments(self, p, local, family, label, ndepth):
        if local is None:
            return np.array([1.]), np.array([p[4]]), np.array([p[5]])
        if family == 'old':
            frac = p[6]
            b1 = [p[4]+local[1], p[4]] if label == 0 else [p[4], p[4]+local[1]]
            b2 = [p[5]+local[2], p[5]] if label == 0 else [p[5], p[5]+local[2]]
            return np.array([frac, 1-frac]), np.array(b1), np.array(b2)
        u = (np.arange(ndepth)+.5)/ndepth
        b1, b2 = tensor_components(p, local, u)
        return np.full(ndepth, 1/ndepth), b1, b2

    def local(self, p, local, label, axes, x, rows, family='graded', ndepth=32,
              independent=False, return_transfer=False):
        self.budget.check()
        wave, angle, azimuth = np.asarray(axes).T
        x, rows = np.asarray(x), np.asarray(rows, int)
        d = p[0]+p[1]*x+p[2]*x*x+(0 if local is None else local[0])
        fractions, b1, b2 = self._segments(p, local, family, label, ndepth)
        gen = generator_curl if independent else generator_closed
        a = gen(wave[None, :], angle[None, :], azimuth[None, :], p[3], b1[:, None], b2[:, None])
        values, vectors = np.linalg.eig(a)
        inverses = np.linalg.inv(vectors)
        conditions = np.linalg.cond(vectors)
        total = np.broadcast_to(np.eye(4, dtype=complex), (len(x), 4, 4)).copy()
        for s, fraction in enumerate(fractions):
            self.budget.check()
            phase = 2j*np.pi*d*fraction/wave[rows]
            vals = values[s, rows]
            basis = vectors[s, rows]
            step = (basis*np.exp(phase[:, None]*vals)[:, None, :])@inverses[s, rows]
            ill = conditions[s, rows] > 1e8
            if np.any(ill):
                for j in np.flatnonzero(ill):
                    step[j] = expm(phase[j]*a[s, rows[j]])
            if not np.isfinite(step).all():
                raise FloatingPointError('Nonfinite trusted depth transfer')
            total = step@total  # depth increases air->substrate; order is physical
            self.budget.counters['local_4x4_segment_products'] += len(x)
        jones, transmitted, transbasis = boundary(total, wave[rows], angle[rows])
        if return_transfer:
            return jones, transmitted, transbasis, total
        return jones

    def _samples(self, settings, stripe, coherent):
        xs, weights, modes, rows, zones = [], [], [], [], []
        edges = (stripe[0]-stripe[1], stripe[0], stripe[0]+stripe[1])
        for row, (_, _, _, center, half) in enumerate(settings):
            cuts = [center-half, center+half]
            cuts += [e for e in edges if center-half < e < center+half]
            if coherent:
                cuts.append(center)
            cuts = sorted(set(cuts))
            for lo, hi in zip(cuts[:-1], cuts[1:]):
                mid = (lo+hi)/2
                if hi-lo <= 1e-13:
                    continue
                xx = mid+(hi-lo)/2*self.z
                zone = 1 if edges[0] < mid < edges[1] else 2 if edges[1] < mid < edges[2] else 0
                xs.extend(xx)
                weights.extend((hi-lo)/(2*half)*self.wz)
                modes.extend([0 if mid < center else 1]*len(xx))
                rows.extend([row]*len(xx))
                zones.extend([zone]*len(xx))
        return tuple(np.asarray(v) for v in (xs, weights, modes, rows, zones))

    def jones_samples(self, p, settings, stripe, family, labels, ndepth, independent, coherent):
        x, weights, modes, rows, zones = self._samples(settings, stripe, coherent)
        rows = rows.astype(int)
        jones = np.zeros((len(x), 2, 2), complex)
        d = p[0]+p[1]*x+p[2]*x*x
        for zone in (0, 1, 2):
            selected = zones == zone
            if not np.any(selected):
                continue
            local = None if zone == 0 else p[7:10] if zone == 1 else p[10:13]
            label = 0 if zone == 0 else labels[zone-1]
            jones[selected] = self.local(p, local, label, np.asarray(settings)[:, :3],
                                         x[selected], rows[selected], family, ndepth, independent)
            if zone:
                d[selected] += local[0]
        return x, weights, modes.astype(int), rows, jones, d

    def incoherent(self, p, settings, stripe, family='graded', labels=(0, 0),
                   ndepth=32, independent=False, purpose='initial'):
        self.budget.prediction(purpose)
        p, settings, stripe = self._validate(p, settings, stripe)
        x, weights, _, rows, jones, _ = self.jones_samples(
            p, settings, stripe, family, labels, ndepth, independent, False)
        matrices = []
        for row in range(len(settings)):
            pick = rows == row
            tensor = np.einsum('x,xjk,xil->jkil', weights[pick]/2,
                               jones[pick], jones[pick].conj(), optimize=True)
            matrices.append(np.einsum('abjkil,jkil->ab', self.weights, tensor).real)
        raw = np.asarray(matrices)
        intensity = raw[:, 0, 0]
        if (intensity <= 0).any() or not np.isfinite(raw).all():
            raise FloatingPointError('Invalid trusted incoherent Mueller power')
        return raw/intensity[:, None, None], intensity

    def active(self, p, settings, stripe, phases, polarizations, family='graded',
               labels=(0, 0), ndepth=32, independent=False, purpose='active'):
        self.budget.prediction(purpose)
        p, settings, stripe = self._validate(p, settings, stripe)
        x, weights, modes, rows, jones, thickness = self.jones_samples(
            p, settings, stripe, family, labels, ndepth, independent, True)
        measured = []
        for row, (wave, theta, _, center, half) in enumerate(settings):
            pick = rows == row
            xi = (x[pick]-center)/half
            plane = np.exp(-2j*(2*np.pi/wave)*np.cos(np.deg2rad(theta))*(thickness[pick]-525.))
            fourier = np.exp(-1j*self.t[:, None]*xi[None, :])*plane[None, :]*weights[pick]/np.sqrt(2*np.pi)
            pol = polarizations[row//7]
            u = np.array([np.cos(pol['input'][0]), np.exp(1j*pol['input'][1])*np.sin(pol['input'][0])])
            v = np.array([np.cos(pol['analyzer'][0]), np.exp(1j*pol['analyzer'][1])*np.sin(pol['analyzer'][0])])
            scalar = np.einsum('i,xij,j->x', v.conj(), jones[pick], u)
            amps = np.stack([fourier[:, modes[pick] == a]@scalar[modes[pick] == a] for a in (0, 1)], axis=1)
            psi = phases[row]
            gamma = np.array([[.5, .375*np.exp(1j*psi)], [.375*np.exp(-1j*psi), .5]])
            value = np.einsum('t,ab,ta,tb->', self.wt, gamma, amps, amps.conj()).real
            if not np.isfinite(value) or value < -1e-10 or value > 1+1e-9:
                raise FloatingPointError('Invalid trusted passive selected-port power')
            measured.append(value)
        return np.asarray(measured)/self.eta(phases)

    @staticmethod
    def _validate(p, settings, stripe):
        p, settings, stripe = np.asarray(p, float), np.asarray(settings, float), np.asarray(stripe, float)
        if p.shape != (13,) or stripe.shape != (2,) or settings.ndim != 2 or settings.shape[1] != 5:
            raise ValueError('Author candidate shape')
        if not np.isfinite(p).all() or not np.isfinite(settings).all() or not np.isfinite(stripe).all():
            raise ValueError('Nonfinite author candidate')
        if stripe[1] <= 0:
            raise ValueError('Invalid stripe width')
        return p, settings, stripe


def independent_continuous_transfer(p, local, setting, x, budget):
    """Two fixed diagnostic points only; no inverse/continuous-mesh search."""
    wave, angle, azimuth = setting[:3]
    d = p[0]+p[1]*x+p[2]*x*x+local[0]
    calls = 0
    def rhs(u, flat):
        nonlocal calls
        budget.check()
        calls += 1
        budget.counters['independent_ODE_RHS'] += 1
        if calls > 4000:
            raise StopProbe('Fixed independent ODE RHS4000 limit; no continuation')
        b1, b2 = tensor_components(p, local, u)
        a = generator_curl(wave, angle, azimuth, p[3], b1, b2)
        return ((2j*np.pi*d/wave)*a@flat.reshape(4, 4)).ravel()
    budget.counters['independent_ODE_calls'] += 1
    sol = solve_ivp(rhs, (0., 1.), np.eye(4, dtype=complex).ravel(),
                    method='DOP853', rtol=2e-10, atol=2e-12)
    if not sol.success:
        raise FloatingPointError('Independent continuous-z ODE failed')
    return sol.y[:, -1].reshape(4, 4), calls
