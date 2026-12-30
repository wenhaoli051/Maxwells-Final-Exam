"""Exact indicator Fourier coefficients for straight-edged periodic inclusions."""

import numpy as np


def area(poly):
    same=np.asarray(poly,dtype=float)
    nxt=np.roll(same,-1,axis=0)
    return float(.5*np.sum(same[:,0]*nxt[:,1]-same[:,1]*nxt[:,0]))


def polygon_coefficients(vertices,frequencies):
    """Return the Fourier integral in cycles per unit length for CCW polygon edges."""
    start=np.asarray(vertices,dtype=float)
    end=np.roll(start,-1,axis=0)
    edge=end-start
    center=(end+start)*.5
    q=np.asarray(frequencies,dtype=float)
    positive=area(start)
    if positive<=0:
        raise ValueError('Vertices must be counterclockwise')
    sizes=np.sum(q*q,axis=-1)
    angular=q@center.T
    projection=q@edge.T
    outward=q[...,0,None]*edge[:,1]-q[...,1,None]*edge[:,0]
    summed=np.sum(outward*np.exp(-2j*np.pi*angular)*np.sinc(projection),axis=-1)
    y=np.full(q.shape[:-1],positive,complex)
    np.divide(1j*summed,2*np.pi*sizes,out=y,where=sizes>0)
    return y


def inverse_permittivity_table(box,air_polygons,epsilon,max_m,max_n):
    """Build a modulo-indexed table including every requested integer difference."""
    ncol,nrow=2*max_m+1,2*max_n+1
    x=np.rint(np.fft.fftfreq(ncol)*ncol)/box[0]
    y=np.rint(np.fft.fftfreq(nrow)*nrow)/box[1]
    xx,yy=np.meshgrid(x,y,indexing='ij')
    q=np.stack((xx,yy),axis=-1)
    cell=box[0]*box[1]
    air=sum(polygon_coefficients(poly,q) for poly in air_polygons)/cell
    eta=(1-1/epsilon)*air
    eta[0,0]+=1/epsilon
    if not np.isfinite(eta).all() or not (1/epsilon<=eta[0,0].real<=1):
        raise ValueError('Analytical inverse material coefficients are not physical')
    if max(abs(eta-(eta[np.ix_(np.mod(-np.arange(ncol),ncol),np.mod(-np.arange(nrow),nrow))]).conj()).ravel())>2e-13:
        raise ValueError('Real dielectric has to give Hermitian Fourier coefficients')
    return eta,float(air[0,0].real)


if __name__=='__main__':
    # Manufactured rectangular aperture and diagonal phase translation identity.
    center=np.array([.13,.46]); width=np.array([.21,.37]); xl,zl=center-width/2; xr,zr=center+width/2
    rect=np.array([[xl,zl],[xr,zl],[xr,zr],[xl,zr]])
    q=np.array([[0.,0.],[1.,2.],[-3.,7.],[.2,-.095],[2.5,0.],[0.,-.1]])
    closed=np.prod(width)*np.prod(np.sinc(q*width),axis=-1)*np.exp(-2j*np.pi*(q@center))
    assert np.max(abs(polygon_coefficients(rect,q)-closed))<2e-15
    domain=np.stack([rect,rect+.5])
    tab,_=inverse_permittivity_table((1.,1.),domain,2.,6,7)
    m=np.rint(np.fft.fftfreq(13)*13).astype(int)[:,None]
    n=np.rint(np.fft.fftfreq(15)*15).astype(int)[None,:]
    assert np.max(abs(tab[(m+n)%2!=0]))<4e-16
