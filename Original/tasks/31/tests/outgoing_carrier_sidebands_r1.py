"""Locate outgoing field/carrier perturbation poles around qualified bright equilibria."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import time

import numpy as np
from scipy.linalg import expm
from scipy.optimize import root

from nonlinear_outgoing_cw_r1 import CAVITIES, RESOLUTIONS, Material, C, COHERENT, RELAX, WIDTH, digest, sheet
from qw_projected_time_preflight_r1 import DEPHASE, NP


RULE = '31_near_band_1p2_eV'
GROWTH_GRID = (-.25, .04, .25)
ROOT_MATCH = .10
ACCEPTABLE_RESIDUAL = 2.e-8


def layer_exponential(matrix):
    """Batched scaling and squaring. The retained Taylor argument has infinity norm <= 1."""
    norm = float(np.max(np.sum(abs(matrix),axis=2)))
    if not np.isfinite(norm) or norm>32.:
        raise FloatingPointError('Unbounded optical-cell generator while finding a sideband')
    scale = 0 if norm<=1. else int(np.ceil(np.log2(norm)))
    argument = matrix/(2**scale)
    product = np.broadcast_to(np.eye(4,dtype=complex),matrix.shape)
    series = product.copy()
    for order in range(1,19):
        product = (product@argument)/order
        series += product
    for _ in range(scale):
        series = series@series
    return series




class Sideband:
    def __init__(self, field_file, profile_file, splits):
        with np.load(field_file, allow_pickle=False) as data:
            self.center = float(data['k_rad_per_um']) * C
            self.e = np.asarray(data['field'], dtype=complex)
            self.n = data['relative_sheet_carrier'] * sheet(float(data['pump_effective_a_cm2']))
        with np.load(profile_file, allow_pickle=False) as data:
            self.epsilon = np.repeat(data['profile'], splits) ** 2
        if self.epsilon.shape != self.e.shape or np.any(self.n <= 0.):
            raise ValueError('Expected physical pointwise CW data on exactly the optical grid')
        self.dx = WIDTH / len(self.e)
        self.m = Material()
        self.w, occ = self.m.population(self.n)
        z = self.n[:, None, None] * self.m.fill[None, None, :]
        self.wn = -(occ * (1.-occ) * self.m.fill[None,None,:] / (-np.expm1(-z))).sum(axis=2)
        self.polarization_weight = self.m.chi / COHERENT
        p, q = self.polar_response(0j, False)
        self.z = self.e * ((self.w * (p-q)) @ self.m.states)

    def polar_response(self, s, dual):
        delta = self.m.frequency - self.center
        sum_frequency = self.m.frequency + self.center
        if dual:
            return -1j*COHERENT/(s+DEPHASE-1j*delta), 1j*COHERENT/(s+DEPHASE+1j*sum_frequency)
        return 1j*COHERENT/(s+DEPHASE+1j*delta), -1j*COHERENT/(s+DEPHASE-1j*sum_frequency)

    def driven_carrier(self, p, q, pbar, qbar):
        e, eb = self.e, self.e.conjugate()
        z, zb = (p-q)*self.m.states, (pbar-qbar)*self.m.states
        carrier_factor = COHERENT/(1j*NP)
        d_f = carrier_factor*(eb*(self.w@z)-self.z.conjugate())
        d_fb = carrier_factor*(self.z-e*(self.w@zb))
        d_n = carrier_factor*(abs(e)**2*((self.wn@z)-(self.wn@zb)))
        return d_f,d_fb,d_n

    def dielectric_matrix(self, s, mobile):
        e, eb = self.e, self.e.conjugate()
        p, q = self.polar_response(s, False)
        pbar, qbar = self.polar_response(s, True)
        m = self.polarization_weight
        u, ub = (p+q)*m, (pbar+qbar)*m
        eps = np.zeros((len(e), 2, 2), dtype=complex)
        eps[:,0,0] = self.epsilon-self.m.anchor+self.w@u
        eps[:,1,1] = self.epsilon-self.m.anchor+self.w@ub
        if not mobile:
            return eps, None
        d_f,d_fb,d_n = self.driven_carrier(p,q,pbar,qbar)
        denominator = s+RELAX-d_n
        margin = float(np.min(abs(denominator)))
        if margin < 1.e-10:
            raise FloatingPointError('Local carrier elimination became singular')
        material = np.stack((e*(self.wn@u),eb*(self.wn@ub)),axis=1)
        feedback = np.stack((d_f,d_fb),axis=1) / denominator[:,None]
        return eps + material[:,:,None] * feedback[:,None,:], margin

    def advances(self, s, mobile):
        eps, denominator = self.dielectric_matrix(s,mobile)
        k = np.array([self.center+1j*s,-self.center+1j*s])/C
        matrix = np.zeros((len(eps),4,4),dtype=complex)
        matrix[:,0,2], matrix[:,1,3] = 1j*k
        matrix[:,2:,:2] = 1j*k[None,:,None]*eps
        return matrix, layer_exponential(matrix*self.dx), denominator

    def propagate(self, s, mobile, inspect=False):
        matrix, advances, denominator = self.advances(s,mobile)
        result = np.concatenate((np.eye(2,dtype=complex),-np.eye(2,dtype=complex)))
        for transfer in advances:
            result = transfer@result
        residual = result[2:] - result[:2]
        norm = float(np.linalg.norm(result))
        if norm < 1.e-13 or not np.isfinite(norm):
            raise FloatingPointError('Ill-scaled two-frequency outgoing transfer')
        if inspect:
            _, _, vectors = np.linalg.svd(residual/norm)
            left = vectors[-1].conjugate()
            y = np.r_[left,-left]
            mids = []
            for half,step in zip(layer_exponential(matrix*self.dx*.5),advances,strict=True):
                mids.append((half@y)[:2])
                y = step@y
            field = np.asarray(mids)
            shape = np.sum(abs(field)**2,axis=1)
            cw_shape = abs(self.e)**2
            length = self.dx * np.sum(shape)**2 / np.sum(shape**2)
            overlap = np.dot(shape,cw_shape) / np.sqrt(np.dot(shape,shape)*np.dot(cw_shape,cw_shape))
            return field, {'participation_length_um':float(length),'intensity_overlap_with_original_lasing_mode':float(overlap),
                           'left_to_total_outward_sideband_power':float(np.sum(abs(left)**2)/(np.sum(abs(left)**2)+np.sum(abs(y[:2])**2)))}
        return residual/norm, denominator

    def determinant(self,s,mobile):
        pair, _ = self.propagate(s,mobile)
        return np.linalg.det(pair)

    def static_checks(self):
        pair, den = self.propagate(0j,True)
        phase = float(np.linalg.norm(pair @ np.array([1j,-1j]))/np.sqrt(2))
        spot = .17+4.9j
        a, b = (self.determinant(x,True) for x in (spot,spot.conjugate()))
        symmetry = float(abs(a.conjugate()-b))
        matrices,actual,_ = self.advances(spot,True)
        selected = np.linspace(0,len(matrices)-1,9,dtype=int)
        independent_exponential = float(np.max(abs(expm(matrices[selected]*self.dx)-actual[selected])))
        p, q = self.polar_response(0j,False)
        independent = self.m.kernel(self.center)*self.m.chi
        zero_material_error = float(np.max(abs((p+q)*self.polarization_weight-independent)))
        eps, _ = self.dielectric_matrix(0j,True)
        frozen, _ = self.dielectric_matrix(0j,False)
        phase_source = np.stack((1j*self.e,-1j*self.e.conjugate()),axis=1)
        phase_feedback_error = float(np.max(abs(np.einsum('nij,nj->ni',eps-frozen,phase_source))))
        _, _, d_n = self.driven_carrier(p,q,*self.polar_response(0j,True))
        _, _, rate = self.m.gain_coefficients(self.center)
        n_up = self.m.population(self.n*(1.+1.e-5))[0]
        n_down = self.m.population(self.n*(1.-1.e-5))[0]
        d_n_static = abs(self.e)**2*((n_up-n_down)@rate)/(2.e-5*self.n)
        carrier_derivative_error = float(np.max(abs(d_n-d_n_static))/ max(1.e-12,np.max(abs(d_n_static))))
        return {'global_phase_null_relative_norm':phase,'static_min_carrier_denominator_per_ps':den,
                'conjugation_error':symmetry,'electromagnetic_kernel_error':zero_material_error,
                'batched_exponential_absolute_error_vs_independent_pade':independent_exponential,
                'local_phase_feedback_error':phase_feedback_error,'independent_carrier_derivative_relative_error':carrier_derivative_error,
                'passed':bool(phase<2.e-5 and symmetry<1.e-10 and zero_material_error<1.e-12 and independent_exponential<1.e-12
                              and phase_feedback_error<1.e-12 and carrier_derivative_error<1.e-6)}


def solve_near(model, frequencies, mobile, out, label):
    retained, attempts = [], []
    for frequency in frequencies:
        for growth in GROWTH_GRID:
            def residual(q):
                if not np.isfinite(q).all() or max(abs(q)) > 500.:
                    return (1.,1.)
                try:
                    d = model.determinant(complex(*q),mobile)
                except FloatingPointError:
                    return (1.,1.)
                return d.real,d.imag

            result = root(residual,(growth,frequency),method='hybr',options={'xtol':2.e-9,'maxfev':85})
            pole = complex(*result.x)
            outgoing, local = None,None
            invalid = None
            if not np.isfinite(result.x).all() or max(abs(result.x))>=500.:
                invalid = 'Root iteration left the finite optical-frequency domain'
            else:
                try:
                    outgoing,local = model.propagate(pole,mobile)
                except FloatingPointError as reason:
                    invalid = str(reason)
            error = float(np.linalg.norm(residual(result.x)))
            singular = None if outgoing is None else float(np.linalg.svd(outgoing,compute_uv=False)[-1])
            matches_band = abs(pole.imag-frequency) < 4. and abs(pole.real)<3.
            resolved = bool(matches_band and error<ACCEPTABLE_RESIDUAL and singular is not None and singular<5.e-7
                            and (local is None or local>1.e-8))
            attempted_pole = [pole.real,pole.imag] if np.isfinite(result.x).all() else None
            attempts.append({'initial':[growth,frequency],'pole_real_imag':attempted_pole,
                             'reported_requested_root':bool(result.success),'outgoing_residual':error,
                             'outgoing_min_singular':singular,'local_carrier_denominator_margin':local,
                             'evaluation_issue':invalid,'resolved':resolved})
            if resolved and not any(abs(pole-other)<1.e-3 for other in retained):
                retained.append(pole)
    retained.sort(key=lambda v:v.imag)
    mode_rows = []
    for index, pole in enumerate(retained):
        field, physical = model.propagate(pole,mobile,inspect=True)
        path = out/f'{label}_{"mobile" if mobile else "frozen"}_{index}.npz'
        np.savez_compressed(path,z_um=(np.arange(len(field))+.5)*model.dx,sideband_fields=field,
                            original_cw_field=model.e,original_carrier=model.n,pole_ps=pole)
        mode_rows.append({'pole_real_imag':[pole.real,pole.imag],'file':path.name,'sha256':digest(path),**physical})
    return {'poles_real_imag':[[p.real,p.imag] for p in retained],'attempts':attempts,'pole_fields':mode_rows}








