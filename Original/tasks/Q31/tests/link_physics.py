"""Independent group-moment and coherent Jones-channel calculations."""

from dataclasses import dataclass
import itertools

import numpy as np


def integer_group_transports(d):
    """Enumerate all nonnegative integral 3-group transports with marginals d."""
    for a, b, c, e in itertools.product(range(d[0]+1),range(d[0]+1),range(d[0]+1),range(d[1]+1)):
        trial = np.array([[a,b,d[0]-a-b],[c,e,d[1]-c-e],[d[0]-a-c,d[1]-b-e,0]])
        trial[-1,-1] = d[2]-sum(trial[-1,:2])
        if np.min(trial)>=0 and np.all(np.sum(trial,axis=0)==d):
            yield trial


@dataclass
class Channel:
    spec: dict

    def __post_init__(self):
        self.d = np.asarray(self.spec["group_degeneracies"])
        self.size = int(sum(self.d))
        self.groups = np.repeat(np.arange(len(self.d)),self.d)
        self.membership = np.eye(len(self.d))[self.groups]
        self.weights = self.d/self.size
        self.remove_mean = np.eye(len(self.d))-self.weights[None,:]
        self.omega = self.spec["omega_scale_rad_per_ps"]
        self.calibration = {k:self.remove_mean @ np.asarray(v) for k,v in self.spec["calibrated_group_delay_ps"].items()}
        self.hs = {k:self.remove_mean @ np.asarray(v) for k,v in self.spec["shared_error_loading_ps"].items()}
        self.hl = {k:self.remove_mean @ np.asarray(v) for k,v in self.spec["local_error_loading_ps"].items()}
        pump = self.spec["chromatic_permuter_generator_ps"]
        self.h = np.diag(pump["diagonal"])
        for i,j,value in pump["symmetric_offdiag"]:
            self.h[i,j] += value
            self.h[j,i] += value
        self.h -= np.trace(self.h)/self.size*np.eye(self.size)
        self.lam,self.vec = np.linalg.eigh(self.h)

    def inputs(self, method, fraction):
        if method=="ab":
            return ("A","A","B","B"), np.array([fraction,fraction,1-fraction,1-fraction])/2.
        if method=="self":
            return ("S","S","S","S"), np.full(4,.25)
        raise ValueError("unknown design")

    def permutation(self, mapping):
        out = np.eye(self.size)[mapping].T
        return out

    def transport(self, perm):
        return self.membership.T @ (abs(perm)**2) @ self.membership

    def canonical_permutation(self, counts):
        destinations = [iter(np.flatnonzero(self.groups==g)) for g in range(len(self.d))]
        mapping = []
        for column in counts.T:
            for row,num in enumerate(column):
                mapping.extend(int(next(destinations[row])) for _ in range(int(num)))
        return mapping

    def rotation(self, key, power):
        mat = np.eye(self.size)
        c,s = np.sqrt(1-power),np.sqrt(power)
        for i,j in self.spec[key]:
            row_i,row_j = mat[[i,j]].copy()
            mat[[i,j]] = [c*row_i-s*row_j, s*row_i+c*row_j]
        return mat

    def cores(self, method, perm, scenario):
        setup = self.spec["noise_scenarios"][scenario]
        weak = self.rotation("intra_rotations_source_target",setup["mix_power"])
        end = self.rotation("scrambler_rotations_source_target",setup["scrambler_power"])
        mid = np.eye(self.size) if method=="ab" else self.permutation(perm)
        return [weak,mid,weak,end]

    def moments(self, method, design, scenario, x, periods, error, *, shared_independent=False):
        """Exact mean trace variance for the achromatic-permuter ensemble."""
        if error not in {"clean","local","full"}:
            raise ValueError("unknown error regime")
        fraction,perm = (design, None) if method=="ab" else (.5,design)
        types,length = self.inputs(method,fraction)
        powers = [self.transport(v)/self.d[None,:] for v in self.cores(method,perm,scenario)]
        omega_powers = np.array([1.,x,x*x])
        nominal = np.stack([self.calibration[k] @ omega_powers for k in types])
        shared = np.stack([self.hs[k] for k in types])
        local = np.stack([self.hl[k] for k in types])
        eye = np.eye(len(self.d))
        exp_covariance = self.spec["noise_scenarios"][scenario]["error_scale"]**2
        accrued = dict(clean=0.0,local=0.0,shared=0.0)
        for i in range(4*periods):
            a = i%4
            pull = eye.copy()
            for j in range(i,4*periods):
                b = j%4
                w = np.diag(self.weights) @ pull.T
                scale = length[a]*length[b]*(2. if i<j else 1.)
                accrued["clean"] += scale * float(nominal[a] @ w @ nominal[b])
                if i//2==j//2:
                    accrued["local"] += scale*exp_covariance*float(np.sum(w*(local[a] @ local[b].T)))
                if not shared_independent or i//2==j//2:
                    accrued["shared"] += scale*exp_covariance*float(np.sum(w*(shared[a] @ shared[b].T)))
                pull = powers[b] @ pull
        total = accrued["clean"]
        if error!="clean":
            total += accrued["local"]
        if error=="full":
            total += accrued["shared"]
        return total,accrued

    def haar(self, rng, count):
        result = np.zeros((count,self.size,self.size),dtype=complex)
        start = 0
        for d in self.d:
            normals = rng.normal(size=(count,d,d))+1j*rng.normal(size=(count,d,d))
            try:
                q,r = np.linalg.qr(normals)
            except (ValueError,np.linalg.LinAlgError):
                pairs = [np.linalg.qr(matrix) for matrix in normals]
                q,r = (np.stack(part) for part in zip(*pairs))
            diag = np.diagonal(r,axis1=-2,axis2=-1)
            q *= (diag/abs(diag))[:,None,:]
            result[:,start:start+d,start:start+d] = q
            start += d
        return result

    def realizations(self, seed, count, periods):
        rng = np.random.Generator(np.random.PCG64(seed))
        shared = rng.normal(size=(count,3))
        local = rng.normal(size=(2*periods,count,3))
        edges = [(self.haar(rng,count),self.haar(rng,count)) for _ in range(4*periods-1)]
        return shared,local,edges

    def cascade(self, method, design, scenario, x, periods, realized, error="full",
                chromatic=True, reversed_permuter=False):
        """Coherently propagate the Jones matrix and its physical omega derivative."""
        fraction,perm = (design,None) if method=="ab" else (.5,design)
        types,length = self.inputs(method,fraction)
        cores = self.cores(method,perm,scenario)
        if reversed_permuter and method=="self":
            cores[1] = cores[1].T
        sh,lo,edges = realized
        count = sh.shape[0]
        u = np.broadcast_to(np.eye(self.size,dtype=complex),(count,self.size,self.size)).copy()
        du = np.zeros_like(u)
        phase = [x,x*x/2.,x*x*x/3.]
        freq = [1.,x,x*x]
        err = self.spec["noise_scenarios"][scenario]["error_scale"]
        dispersive = bool(chromatic and method=="self")
        if dispersive:
            expx = (self.vec*np.exp(1j*self.omega*x*self.lam)) @ self.vec.T
            cores[1] = cores[1] @ expx
            core_derivative = cores[1] @ (1j*self.h)
        for i in range(4*periods):
            j = i%4
            fiber = types[j]
            ba = np.zeros((count,len(self.d)))
            if error!="clean":
                ba += lo[i//2] @ self.hl[fiber].T
            if error=="full":
                ba += sh @ self.hs[fiber].T
            ba *= err
            q = length[j]*(self.calibration[fiber] @ freq + ba)
            p = self.omega*length[j]*(self.calibration[fiber] @ phase + x*ba)
            factor = np.exp(1j*p[:,self.groups,None])
            du = factor*(du+1j*q[:,self.groups,None]*u)
            u = factor*u
            if i+1==4*periods:
                break
            left,right = edges[i]
            kick = left @ cores[j] @ right
            if j==1 and dispersive:
                du = kick @ du + (left @ core_derivative @ right) @ u
            else:
                du = kick @ du
            u = kick @ u
        return u,du

    def metrics(self,u,du):
        q = -1j*(np.swapaxes(u.conj(),-1,-2) @ du)
        sym = (q + np.swapaxes(q.conj(),-1,-2))/2.
        try:
            spectrum = np.linalg.eigvalsh(sym)
        except (ValueError,np.linalg.LinAlgError):
            spectrum = np.stack([np.linalg.eigvalsh(matrix) for matrix in sym])
        spectrum -= spectrum.mean(axis=1,keepdims=True)
        spreads = np.ptp(spectrum,axis=1)
        return {"variance":float(np.mean(spectrum**2)),
                "q95_width":float(np.quantile(spreads,.95)),
                "median_width":float(np.median(spreads)),
                "hermitian_defect":float(np.max(abs(q-sym)) / max(1.,np.max(abs(sym)))),
                "eigenvalues":spectrum}
