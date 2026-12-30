"""Lens-relayed paper-style trefoil beam with actual quantized relief calibration."""

import argparse
import json
from pathlib import Path
from time import monotonic

import numpy as np
from scipy import fft, ndimage, special

from knot import analyze, classify
from pixel_meep import CFG, P, solve, transfer


def aperture():
    n=CFG["macro_side"]
    pitch=2*CFG["pixel_pitch"]
    x=(np.arange(n)-(n-1)/2)*pitch
    xx,yy=np.meshgrid(x,x)
    r2=(xx**2+yy**2)/CFG["coordinate_waist"]**2
    incident=np.exp(-(xx**2+yy**2)/CFG["illumination_waist"]**2)*(r2<4.85**2)
    return xx,yy,r2,incident






def volume(waist_field, nxy, nz):
    n=waist_field.shape[0]
    pitch=2*CFG["pixel_pitch"]
    waist=CFG["coordinate_waist"]
    k0=2*np.pi
    z_rayleigh=np.pi*waist**2
    widened=np.pad(waist_field,((n//2,n//2),(n//2,n//2)))
    m=widened.shape[0]
    factor=2
    f=fft.fftfreq(m,d=pitch)
    fx,fy=np.meshgrid(f,f)
    axial=k0*(np.sqrt(1-fx**2-fy**2)-1)
    passed=(fx**2+fy**2<=CFG["relay_numerical_aperture"]**2)
    grid_spec=fft.fft2(widened)*passed*np.sinc(fx*pitch)*np.sinc(fy*pitch)
    x=np.linspace(*CFG["transverse_window_in_waists"],nxy)
    z=np.linspace(*CFG["axial_window_in_rayleighs"],nz)
    origin=(m-1)/2*factor
    a,b=np.meshgrid(x*waist/pitch*factor+origin,x*waist/pitch*factor+origin)
    padding=(factor-1)*m//2
    output=np.empty((nz,nxy,nxy),dtype=np.complex64)
    for index,loc in enumerate(z):
        coeff=fft.fftshift(grid_spec*np.exp(1j*axial*(z_rayleigh*loc)))
        u=fft.ifft2(fft.ifftshift(np.pad(coeff,padding)))*factor**2
        output[index]=ndimage.map_coordinates(u.real,[b,a],order=3)+1j*ndimage.map_coordinates(u.imag,[b,a],order=3)
    return output,(z,x,x)




