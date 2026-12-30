"""Generic homogeneous anisotropic Maxwell and polarization algebra only.

No specimen parameterization, profile integrator, graded-film solver, fitting,
truth, observations or author solution is included.
"""
import numpy as np

STOKES = np.array([[[1, 0], [0, 1]], [[1, 0], [0, -1]],
                   [[0, 1], [1, 0]], [[0, -1j], [1j, 0]]])
MUELLER_WEIGHTS = .5*np.einsum('aij,bkl->abjkil', STOKES, STOKES)


def maxwell_generator(epsilon, q):
    """A for d(Ex,Ey,Z0Hx,Z0Hy)/dz=i*k0*A*F, mu=1, ky=0.

    epsilon is a supplied3x3 relative tensor in incidence-plane coordinates;
    q=kx/k0. This is one local homogeneous generator, not a profile propagator.
    """
    eps = np.asarray(epsilon, complex)
    if eps.shape != (3, 3) or not np.isfinite(eps).all() or abs(eps[2, 2]) == 0:
        raise ValueError('Finite nonsingular epsilon_zz and3x3 tensor required')
    columns = []
    for ex, ey, hx, hy in np.eye(4):
        ez = (-q*hy-eps[2, 0]*ex-eps[2, 1]*ey)/eps[2, 2]
        hz = q*ey
        dx, dy, _ = eps@np.array([ex, ey, ez])
        columns.append([hy+q*ez, -hx, q*hz-dy, dx])
    return np.asarray(columns, complex).T


def plane_wave_basis(index, q, direction):
    """Unit p/s electric amplitudes; reflected p has positive tangential Ex."""
    cosine = np.sqrt(1-(q/index)**2+0j)
    return np.array([[cosine, 0], [0, 1], [0, -direction*index*cosine], [direction*index, 0]], complex)


def match_transfer(transfer, q, index_in=1., index_out=1.53):
    """Generic boundary match from supplied top-to-bottom4x4transfer;return r,t."""
    t = np.asarray(transfer, complex)
    inc = plane_wave_basis(index_in, q, 1)
    ref = plane_wave_basis(index_in, q, -1)
    out = plane_wave_basis(index_out, q, 1)
    sol = np.linalg.solve(np.concatenate([t@ref, -out], axis=-1), -(t@inc))
    return sol[:2], sol[2:]


def normal_flux(field):
    f = np.asarray(field)
    return .5*np.real(f[..., 0, :]*f[..., 3, :].conj()-f[..., 1, :]*f[..., 2, :].conj())


def stokes(angles):
    a, delta = np.asarray(angles, float)
    if not np.isfinite([a, delta]).all() or not 0 <= a <= np.pi/2 or not -np.pi <= delta <= np.pi:
        raise ValueError('Unit Jones angles outside public limits')
    return np.array([1., np.cos(2*a), np.sin(2*a)*np.cos(delta), np.sin(2*a)*np.sin(delta)])


def depolarization_index(mueller):
    m = np.asarray(mueller)
    return np.sqrt(np.clip((np.sum(m*m, axis=(-2, -1))-1)/3, 0, 1))
