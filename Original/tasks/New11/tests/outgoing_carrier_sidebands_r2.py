"""Use the true midpoint tangent of the verified bright-state spatial map."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import time

import numpy as np
from scipy.linalg import expm
from scipy.optimize import brentq

import outgoing_carrier_sidebands_r1 as original
from nonlinear_outgoing_cw_r1 import C, CAVITIES, RESOLUTIONS, RELAX, digest, sheet


FAILED = '08210e0cd30c7f5a8436676b073d6c11dcdd23940e9586ff5923101df7818fca'
GAUSS_POINT, GAUSS_WEIGHT = np.polynomial.legendre.leggauss(6)


def diagonal_step(k,epsilon,dx):
    """Return homogeneous E,H propagation on the collocated optical cells."""
    n = np.sqrt(epsilon)
    theta = dx*n*k
    ncell = epsilon.shape[0]
    transfer = np.zeros((ncell,4,4),dtype=complex)
    for pol in range(2):
        channel = pol+2
        t,idx = theta[:,pol],n[:,pol]
        c,s = np.cos(t),1j*np.sin(t)
        transfer[:,pol,pol] = transfer[:,channel,channel] = c
        transfer[:,pol,channel],transfer[:,channel,pol] = s/idx,s*idx
    return transfer


class TangentSideband(original.Sideband):
    def __init__(self, field_file, profile_file, splits):
        super().__init__(field_file,profile_file,splits)
        with np.load(field_file,allow_pickle=False) as data:
            self.launch = complex(data['left_outgoing'])
            self.pump = float(data['pump_effective_a_cm2'])
        k0 = self.center/C
        correction = self.w@(self.m.kernel(self.center)*self.m.chi)-self.m.anchor
        self.cw_index = np.sqrt(self.epsilon+correction)
        self.cw_at_left = []
        e,h = self.launch,-self.launch
        for n in self.cw_index:
            self.cw_at_left.append((e,h))
            f = k0*n*self.dx
            c,s = np.cos(f),1j*np.sin(f)
            e,h = c*e+s*h/n,s*n*e+c*h
        self.cw_at_left = np.asarray(self.cw_at_left)

    def carrier_influence(self,k,eps,coeff,distance):
        """Propagate material forcing from spatially varying CW field over each cell."""
        reduced_index = np.sqrt(eps)
        shared = np.zeros((len(eps),4,1),dtype=complex)
        k0 = self.center/C
        ce,ch = self.cw_at_left.T
        for point,weight in zip(GAUSS_POINT,GAUSS_WEIGHT,strict=True):
            z = distance*(1.+point)/2.
            angle = k0*self.cw_index*z
            optical = np.cos(angle)*ce+1j*np.sin(angle)*ch/self.cw_index
            doubled = np.stack((optical,optical.conjugate()),axis=1)
            remaining = k*reduced_index*(distance-z)
            raw = doubled*coeff*(1j*k)
            shared[:,:2,0] += (weight*distance/2.)*raw*1j*np.sin(remaining)/reduced_index
            shared[:,2:,0] += (weight*distance/2.)*raw*np.cos(remaining)
        return shared

    def steps(self,s,mobile):
        frozen,_ = self.dielectric_matrix(s,False)
        frozen_diag = np.stack((frozen[:,0,0],frozen[:,1,1]),axis=1)
        k = np.array([self.center+1j*s,-self.center+1j*s])/C
        step = diagonal_step(k,frozen_diag,self.dx)
        half = diagonal_step(k,frozen_diag,self.dx/2.)
        middle = half[:,:2,:]
        if not mobile:
            return step,middle,None
        p,q = self.polar_response(s,False)
        pbar,qbar = self.polar_response(s,True)
        coeff = np.stack((self.wn@((p+q)*self.polarization_weight),
                          self.wn@((pbar+qbar)*self.polarization_weight)),axis=1)
        d_f,d_fb,d_n = self.driven_carrier(p,q,pbar,qbar)
        denom = s+RELAX-d_n
        margin = float(np.min(abs(denom)))
        if margin<1.e-10:
            raise FloatingPointError('Local carrier elimination became singular')
        drive = (np.stack((d_f,d_fb),axis=1)/denom[:,None])[:,None,:]
        midpoint_carrier = self.carrier_influence(k,frozen_diag,coeff,self.dx/2.)
        whole_carrier = self.carrier_influence(k,frozen_diag,coeff,self.dx)
        center_matrix = np.eye(2,dtype=complex)[None,:,:]-midpoint_carrier[:,:2,:]@drive
        determinant = np.linalg.det(center_matrix)
        if not np.isfinite(determinant).all() or min(abs(determinant))<1.e-10:
            raise FloatingPointError('The local midpoint tangent could not be inverted')
        middle = np.linalg.solve(center_matrix,middle)
        return step+whole_carrier@drive@middle,middle,margin

    def propagate(self,s,mobile,inspect=False):
        step,middle,denominator = self.steps(s,mobile)
        field = np.concatenate((np.eye(2,dtype=complex),-np.eye(2,dtype=complex)))
        for layer in step:
            field = layer@field
        residual = field[2:]-field[:2]
        norm = float(np.linalg.norm(field))
        if norm<1.e-13 or not np.isfinite(norm):
            raise FloatingPointError('Ill-scaled norm in outgoing midpoint tangent')
        if not inspect:
            return residual/norm,denominator
        _,_,v = np.linalg.svd(residual/norm)
        left = v[-1].conjugate()
        y = np.r_[left,-left]
        midpoint_fields = []
        for interval,layer in zip(middle,step,strict=True):
            midpoint_fields.append(interval@y)
            y = layer@y
        sampled = np.asarray(midpoint_fields)
        shape = np.sum(abs(sampled)**2,axis=1)
        cw_shape = abs(self.e)**2
        return sampled,{'participation_length_um':float(self.dx*np.sum(shape)**2/np.sum(shape**2)),
                        'intensity_overlap_with_original_lasing_mode':float(np.dot(shape,cw_shape)/np.sqrt(
                            np.dot(shape,shape)*np.dot(cw_shape,cw_shape))),
                        'left_to_total_outward_sideband_power':float(np.sum(abs(left)**2)/(
                            np.sum(abs(left)**2)+np.sum(abs(y[:2])**2)))}

    def actual_discrete_tangent(self,steps):
        """Check a physical real direction against independent nonlinear finite differences."""
        u = self.launch
        h = -self.launch
        scale = sheet(self.pump)
        _,_,rate = self.m.gain_coefficients(self.center)
        kernel = self.m.kernel(self.center)*self.m.chi
        k = self.center/C
        sample = set(np.linspace(0,len(self.n)-1,9,dtype=int))
        direction = np.array([.43+.35j,-.28+.16j])
        doubled = np.array([direction[0],direction[0].conjugate(),direction[1],direction[1].conjugate()])
        perturb = 1.e-6
        defects,baselines = [],[]
        for i,density in enumerate(self.n):
            w = self.w[i]
            n = np.sqrt(self.epsilon[i]+w@kernel-self.m.anchor)
            a = k*n*self.dx
            if i in sample:
                def root_function(n_local,u_left,h_left):
                    availability = self.m.population(n_local)[0][0]
                    nj = np.sqrt(self.epsilon[i]+availability@kernel-self.m.anchor)
                    th = k*nj*self.dx
                    half = np.cos(th/2)*u_left+1j*np.sin(th/2)*h_left/nj
                    error = RELAX*(scale-n_local)+abs(half)**2*(availability@rate)
                    c,s = np.cos(th),1j*np.sin(th)
                    return error,np.array([c*u_left+s*h_left/nj,s*nj*u_left+c*h_left])

                defect = root_function(density,u,h)[0]
                baselines.append(float(abs(defect)/(RELAX*scale)))

                def shifted(sign):
                    up,hp = np.array([u,h])+sign*perturb*direction
                    n_local = brentq(lambda x:root_function(x,up,hp)[0]-defect,0.,1.1*scale,xtol=1.e-13)
                    return root_function(n_local,up,hp)[1]

                check = (shifted(1)-shifted(-1))/(2*perturb)
                local = (steps[i]@doubled)[[0,2]]
                defects.append(float(np.linalg.norm(check-local)/np.linalg.norm(check)))
            c,s = np.cos(a),1j*np.sin(a)
            u,h = c*u+s*h/n,s*n*u+c*h
        return max(defects),max(baselines)

    def static_checks(self):
        pair, den = self.propagate(0j,True)
        phase = float(np.linalg.norm(pair@np.array([1j,-1j]))/np.sqrt(2))
        spot = .17+4.9j
        a,b = (self.determinant(x,True) for x in (spot,spot.conjugate()))
        symmetry = float(abs(a.conjugate()-b))
        p,q = self.polar_response(0j,False)
        independent = self.m.kernel(self.center)*self.m.chi
        optical = float(np.max(abs((p+q)*self.polarization_weight-independent)))
        zero_mobile,_ = self.dielectric_matrix(0j,True)
        zero_frozen,_ = self.dielectric_matrix(0j,False)
        phase_source = np.stack((1j*self.e,-1j*self.e.conjugate()),axis=1)
        phase_material = float(np.max(abs(np.einsum('nij,nj->ni',zero_mobile-zero_frozen,phase_source))))
        _,_,d_n = self.driven_carrier(p,q,*self.polar_response(0j,True))
        _,_,rate = self.m.gain_coefficients(self.center)
        n_up = self.m.population(self.n*(1.+1.e-5))[0]
        n_down = self.m.population(self.n*(1.-1.e-5))[0]
        d_n_static = abs(self.e)**2*((n_up-n_down)@rate)/(2.e-5*self.n)
        carrier = float(np.max(abs(d_n-d_n_static))/max(1.e-12,np.max(abs(d_n_static))))
        tangent,baseline = self.actual_discrete_tangent(self.steps(0j,True)[0])
        frozen,_ = self.dielectric_matrix(spot,False)
        field_step,_,_ = self.steps(spot,False)
        k = np.array([self.center+1j*spot,-self.center+1j*spot])/C
        sequence = np.linspace(0,len(frozen)-1,9,dtype=int)
        generator = np.zeros((len(sequence),4,4),dtype=complex)
        generator[:,0,2],generator[:,1,3] = 1j*k
        generator[:,2:,:2] = 1j*k[None,:,None]*frozen[sequence]
        transfer = float(np.max(abs(expm(generator*self.dx)-field_step[sequence])))
        return {'global_phase_null_relative_norm':phase,'static_min_carrier_denominator_per_ps':den,
                'conjugation_error':symmetry,'electromagnetic_kernel_error':optical,
                'local_phase_feedback_error':phase_material,'independent_carrier_derivative_relative_error':carrier,
                'frozen_transfer_pade_absolute_error':transfer,'exact_discrete_physical_tangent_relative_error':tangent,
                'retained_cw_carrier_closure_residual_at_tangent_nodes':baseline,
                'passed':bool(phase<2.e-5 and symmetry<1.e-10 and optical<1.e-12 and phase_material<1.e-12
                              and carrier<1.e-6 and transfer<1.e-12 and tangent<2.e-7)}




