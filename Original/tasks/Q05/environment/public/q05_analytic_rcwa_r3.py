"""Public generic Maxwell operations. Supply your own geometry and model; no author design or search driver."""
import numpy as np
from scipy.linalg import solve
from q05_vector_rcwa import RCWA

class AnalyticRCWA(RCWA):

    def modes(self, f, kx, ky, uniform=None):
        if uniform is None:
            return super().modes(f, kx, ky)
        eps = uniform * self.I
        B, C = self.matrices(f, kx, ky, eps, self.I / uniform)
        transverse = (2 * np.pi * (self.orders[:, 0] + kx)) ** 2 + (2 * np.pi * (self.orders[:, 1] + ky)) ** 2
        qa = np.sqrt((2 * np.pi * f) ** 2 * uniform - transverse + 0j)
        opened = (2 * np.pi * complex(f).real) ** 2 * uniform > transverse
        qa = np.where(opened & (qa.real < 0) | ~opened & (qa.imag < 0), -qa, qa)
        q = np.r_[qa, qa]
        E = np.eye(2 * self.N)
        H = C / q[None, :]
        return (q, np.vstack([E, H]), np.vstack([E, -H]))

    def zero_order(self, f, kx, ky, budget):
        budget.tick()
        air = self.modes(f, kx, ky, 1)
        slab = self.modes(f, kx, ky)
        backing = self.modes(f, kx, ky, self.g['epsilon'])
        stack = self.interface(air, slab)
        stack = self.cascade(stack, self.propagate(slab[0], self.g['thickness']))
        stack = self.cascade(stack, self.interface(slab, air))
        stack = self.cascade(stack, self.propagate(air[0], self.g['spacer']))
        stack = self.cascade(stack, self.interface(air, backing))
        stack = self.cascade(stack, self.propagate(backing[0], self.g['backing']))
        stack = self.cascade(stack, self.interface(backing, air))
        iz = [self.zero, self.zero + self.N]
        return (stack[np.ix_([x + 2 * self.N for x in iz], iz)], stack[np.ix_(iz, iz)])
