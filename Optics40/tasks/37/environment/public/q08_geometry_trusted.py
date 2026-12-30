"""Public generic Maxwell operations. Supply your own geometry and model; no author design or search driver."""
import numpy as np
from scipy import sparse
from q08_maxwell_kerr import Grating, cellfraction

class GeometryGrating(Grating):

    def __init__(self, g, n=40, q=0.0, pad=1.5):
        self.n = n
        self.q = q
        self.pad = pad
        L = g['period']
        h = g['bar_height']
        w = g['bar_width']
        bb = g['glass_thickness']
        self.dy = dy = L / n
        self.dz = dz = dy
        self.y = (np.arange(n) + 0.5) * dy - L / 2
        self.nz = nz = int(round((h + bb + 2 * pad) / dz))
        self.z = -bb - pad + (np.arange(nz) + 0.5) * dz
        Y, Z = np.meshgrid(self.y, self.z, indexing='xy')
        bar = cellfraction(Y, dy, -w / 2, w / 2) * cellfraction(Z, dz, 0, h)
        glass = cellfraction(Z, dz, -bb, 0)
        self.chi = bar.ravel()
        self.eps = (1 + (g['bar_index'] ** 2 - 1) * bar + (g['glass_index'] ** 2 - 1) * glass).ravel()
        self.N = n * nz
        self.weights = np.ones(self.N) * dy * dz
        self.orders = np.rint(np.fft.fftfreq(n) * n).astype(int)
        self.i0 = 0
        self.Q = np.exp(1j * self.y[:, None] * (q + 2 * np.pi * self.orders[None, :] / L)) / np.sqrt(n)
        self.cutoff = 4 / dy ** 2 * np.sin((q + 2 * np.pi * self.orders / L) * dy / 2) ** 2
        dx = sparse.diags([-np.ones(n - 1) / dy ** 2, np.full(n, 2 / dy ** 2), -np.ones(n - 1) / dy ** 2], [-1, 0, 1], shape=(n, n), dtype=complex).tolil()
        dx[0, -1] = -np.exp(-1j * q * L) / dy ** 2
        dx[-1, 0] = -np.exp(1j * q * L) / dy ** 2
        dzmat = sparse.diags([-np.ones(nz - 1) / dz ** 2, np.full(nz, 2 / dz ** 2), -np.ones(nz - 1) / dz ** 2], [-1, 0, 1])
        self.L = (sparse.kron(sparse.eye(nz), dx.tocsc()) + sparse.kron(dzmat, sparse.eye(n))).tocsc()
        self.bottom = np.arange(n)
        self.top = np.arange((nz - 1) * n, nz * n)
