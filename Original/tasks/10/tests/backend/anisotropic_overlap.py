"""Mode-coupling integrals in an anisotropic LNOI cross-section."""

from dataclasses import dataclass
import numpy as np


COORDS_MEANING={"crystal_order":"X,Y,Z","engineering_strain":"XX,YY,ZZ,2YZ,2XZ,2XY",
                "impermeability_voigt":"BXX,BYY,BZZ,BYZ,BXZ,BXY; no factor on output shear entries"}


def delta_permittivity(eps,coeff,strain):
    eps=np.asarray(eps,dtype=float)
    p=np.asarray(coeff,dtype=float)
    if p.shape!=(6,6) or np.shape(strain)[-1]!=6 or eps.shape!=(3,) or np.any(eps<=0):
        raise ValueError("Optical tensor, explicit photoelastic convention and strain must agree")
    db=np.einsum("ij,...j->...i",p,strain)
    k=(np.array([0,1,2,1,0,0]),np.array([0,1,2,2,2,1]))
    t=np.zeros(db.shape[:-1]+(3,3),complex)
    t[...,k[0],k[1]]=db
    t[...,k[1],k[0]]=db
    return -t*eps[:,None]*eps[None,:]


def energy(e,eps,weight):
    out=np.sum(abs(e)**2*eps*np.asarray(weight)[...,None])
    if not np.isfinite(out) or out<=0:
        raise ValueError("Mode energy must be positive and finite")
    return float(out)


def volume_integral(e1,e2,op,weight):
    return complex(np.sum(weight*np.einsum("...i,...ij,...j->...", e1.conj(),op,e2)))


@dataclass(frozen=True)
class AxisInterface:
    """For diagonal tensors and an axis-aligned interface only."""
    normal: int
    eps_inside: tuple
    eps_outside: tuple

    def tau_diag(self,eps):
        out=np.asarray(eps,dtype=float).copy()
        out[self.normal]=-1/out[self.normal]
        return out

    def reference_fields(self,e_inside,e_outside):
        normal=self.normal
        f=np.empty_like(e_inside,dtype=complex)
        f[:]=.5*(e_inside+e_outside)
        f[...,normal]=.5*(e_inside[...,normal]*self.eps_inside[normal]+
                         e_outside[...,normal]*self.eps_outside[normal])
        return f

    def continuity(self,e_inside,e_outside):
        a=np.array(e_inside,dtype=complex,copy=True)
        b=np.array(e_outside,dtype=complex,copy=True)
        a[...,self.normal]*=self.eps_inside[self.normal]
        b[...,self.normal]*=self.eps_outside[self.normal]
        return float(np.linalg.norm(a-b)/max(.5*(np.linalg.norm(a)+np.linalg.norm(b)),1e-30))

    def integral(self,mode_1_traces,mode_2_traces,normal_displacement,arc_weight):
        field1=self.reference_fields(*mode_1_traces)
        field2=self.reference_fields(*mode_2_traces)
        tau=self.tau_diag(self.eps_inside)-self.tau_diag(self.eps_outside)
        scale=np.asarray(normal_displacement)*np.asarray(arc_weight)
        return complex(np.sum(field1.conj()*field2*tau*scale[...,None])),{
            "mode1_tangential_E_normal_D_mismatch":self.continuity(*mode_1_traces),
            "mode2_tangential_E_normal_D_mismatch":self.continuity(*mode_2_traces)}


def coupling_ghz(carrier_ghz,bilinear,n1,n2,*,peak_displacement_real_harmonic=True):
    """The exp(-i Ωt) Fourier component of a real peak phasor is half its amplitude."""
    divisor=4 if peak_displacement_real_harmonic else 2
    return complex(-carrier_ghz*bilinear/(divisor*np.sqrt(n1*n2)))


if __name__=="__main__":
    # Manufactured tensor and interface identities, not a device calculation.
    ep=(2.,3.,5.)
    z=np.ones((4,6))
    op=delta_permittivity(ep,np.eye(6),z)
    assert np.all(op[:,0,2]==-10)
    assert np.all(op[:,2,2]==-25)
    u=np.ones((4,3),complex)
    inside=4.+u
    inside[:,2]/=ep[2]
    outside=4.+u
    v=AxisInterface(2,ep,(1.,1.,1.))
    val,audit=v.integral((inside,outside),(inside,outside),np.ones(4),.1)
    assert max(audit.values())==0 and val.real>0 and val.imag==0
