"""Steady outgoing Maxwell–QW states at the same physical pump, with no startup trace."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import time

import numpy as np
from scipy.constants import Boltzmann, elementary_charge
from scipy.optimize import brentq, least_squares
from scipy.special import expit

from qw_projected_time_preflight_r1 import (COHERENT,C,DEPHASE,NP,REFERENCE,RELAX,T_EFFECTIVE,digest)
from qw_linear_current_audit_r1 import dielectric, integration
from quantum_well_sheet_model import (DIPOLE,ELECTRON_EFFECTIVE_MASS,HOLE_EFFECTIVE_MASS,
                                       REDUCED_MASS,GAP_EV,epsilon_0,hbar)


CAVITIES=('uniform','trial_profile')
RULE='31_near_band_1p2_eV'
RESOLUTIONS=(5,10)
WIDTH=10.
GAUSS_X=.5*(1.+np.array([-np.sqrt(.6),0.,np.sqrt(.6)]))
GAUSS_W=np.array([5.,8.,5.])/18.




class Material:
    def __init__(self):
        energy,quadrature=integration(31,1.2)
        self.frequency=(GAP_EV+energy)*elementary_charge/hbar*1.e-12
        self.states=quadrature*REDUCED_MASS*elementary_charge/(np.pi*hbar*hbar)
        self.chi=DIPOLE*self.states/(epsilon_0*T_EFFECTIVE*1.e6)*COHERENT
        self.anchor=float(np.real(np.sum(self.chi*self.kernel(REFERENCE))))
        thermal=Boltzmann*300.
        masses=np.array([ELECTRON_EFFECTIVE_MASS,HOLE_EFFECTIVE_MASS])
        self.fill=NP/(masses/(np.pi*hbar*hbar)*thermal)
        self.energy=energy[:,None]*elementary_charge*REDUCED_MASS/(masses*thermal)[None,:]

    def population(self,n):
        u=np.maximum(1.e-40,np.atleast_1d(n)[:,None,None]*self.fill[None,None,:])
        mu=u+np.log(-np.expm1(-u))
        active=expit(mu-self.energy[None,:,:])
        available=1.-active.sum(axis=2)
        return available,active

    def kernel(self,w):
        return 1./(self.frequency-w-1j*DEPHASE)+1./(self.frequency+w+1j*DEPHASE)

    def gain_coefficients(self,w):
        a=1./(DEPHASE+1j*(self.frequency-w))
        b=1./(DEPHASE-1j*(self.frequency+w))
        return a,b,2.*COHERENT**2/NP*self.states*np.real(a+b)

    def closure(self,k,n0):
        angular=k*C
        a,b,rate=self.gain_coefficients(angular)
        kernel=self.kernel(angular)

        def stimulated(n):
            return self.population(n)[0]@rate

        if not stimulated(n0)[0]<0.:
            raise ValueError('No pumped material gain at the requested outgoing frequency')
        transparency=brentq(lambda n:float(stimulated(n)[0]),0.,n0,xtol=1.e-12)
        # Monotone inverse of the local carrier balance. Values cluster near transparency.
        mixture=np.r_[0.,np.geomspace(1.e-8,1.,1024)]
        density=n0-(n0-transparency)*(1.-mixture[::-1])
        density[-1]=transparency+(n0-transparency)*1.e-10
        fill=self.population(density)[0]
        stim=fill@rate
        intensity=RELAX*(n0-density)/(-stim)
        if not np.all(np.diff(intensity)>0.) or intensity[0]!=0.:
            raise ArithmeticError('The physical carrier-balance inverse is not monotone')
        chi=fill@(kernel*self.chi)-self.anchor
        scaled=np.log1p(intensity/1.e-5)

        def local(e):
            p=abs(e)**2
            arg=np.log1p(p/1.e-5)
            return complex(np.interp(arg,scaled,chi.real),np.interp(arg,scaled,chi.imag)),float(np.interp(arg,scaled,density))

        return local,stimulated,(a,b,transparency,intensity[-1])


def sheet(pump):
    return pump*1.e4*1.e-12/(elementary_charge*RELAX*NP)










