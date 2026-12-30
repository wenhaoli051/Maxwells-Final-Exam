"""Author candidate: cold-section-calibrated SUSY ridge array and carrier dynamics."""

import argparse
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

from ridge_calibration import FMIN,FMAX,KY,N_CLAD,N_CORE,sections,guided_roots


LOSS=.09
ALPHA=1.2
RELAX=.18
PUMP_RATIOS=(1.14,1.28)
SEEDS=(773,5197)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def tridiagonal(diagonal,bond):
    return np.diag(diagonal)+np.diag(bond,1)+np.diag(bond,-1)




@lru_cache(maxsize=256)
def one(w):
    result=guided_roots(sections([w],[]))
    if not result:
        raise ValueError("no guided fundamental")
    return result[0]






def dynamics_matrix(h,gamma,p):
    gain=np.r_[np.full(5,p),np.zeros(len(h)-5)]
    counter=np.zeros(len(h))
    counter[:5]=ALPHA*LOSS
    return -1j*h+np.diag(-gamma+(1.-1j*ALPHA)*gain+1j*counter)


def linears(h,gamma):
    def threshold(order):
        def component(p):
            value=np.linalg.eigvals(dynamics_matrix(h,gamma,p)).real
            return float(np.sort(value)[-order])
        if component(.55)<=0:
            return None
        return float(brentq(component,0.,.55,xtol=1e-9))
    first,second=threshold(1),threshold(2)
    values,v=np.linalg.eig(dynamics_matrix(h,gamma,first))
    mode=v[:,np.argmax(values.real)]
    return first,second,mode


def integrate(h,gamma,pump,seed):
    rng=np.random.default_rng(seed)
    n=len(h)
    y=np.r_[(rng.normal(size=n)+1j*rng.normal(size=n))*1e-7,np.full(5,pump)].astype(complex)
    times=np.linspace(0,7000,1751)
    def rhs(_,z):
        a=z[:n]
        carrier=z[n:].real
        da=-1j*h@a-gamma*a
        da[:5]+=((1.-1j*ALPHA)*carrier+1j*ALPHA*LOSS)*a[:5]
        return np.r_[da,RELAX*(pump-carrier*(1+abs(a[:5])**2))]
    sol=solve_ivp(rhs,(times[0],times[-1]),y,method="DOP853",t_eval=times,
                  rtol=2e-7,atol=1e-9,max_step=8.)
    if not sol.success:
        raise RuntimeError(sol.message)
    return times,sol.y[:n].T,sol.y[n:].real.T


def coordinates(widths,gaps):
    center=np.cumsum(np.r_[0.,(widths[:-1]+widths[1:])/2+gaps])
    return center-.5*(center[0]+center[-1])


def far_matrix(widths,gaps,central_f):
    x=coordinates(widths,gaps)
    angle=np.deg2rad(np.linspace(-60,60,481))
    q=2*np.pi*central_f*np.sin(angle)
    table=np.empty((len(x),len(q)),complex)
    local=np.linspace(-7,7,1401)
    beta=2*np.pi*KY
    for j,w in enumerate(widths):
        f=one(w)
        k=np.sqrt((2*np.pi*N_CORE*f)**2-beta**2)
        decay=np.sqrt(beta**2-(2*np.pi*N_CLAD*f)**2)
        near=np.where(abs(local)<=w/2,np.cos(k*local),
                      np.cos(k*w/2)*np.exp(-decay*(abs(local)-w/2)))
        near/=np.sqrt(np.trapz(near**2,local))
        table[j]=np.trapz(near[:,None]*np.exp(-1j*q*(local[:,None]+x[j])),local,axis=0)
    return angle,table








