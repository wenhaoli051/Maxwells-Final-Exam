"""Carrier and two frequency-shifted Floquet channels for the optically loaded ring."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class OpticalRates:
    carrier_external: float
    carrier_internal: float
    auxiliary_external: float
    auxiliary_internal: float

    def __post_init__(self):
        pairs=(self.carrier_external,self.carrier_internal,self.auxiliary_external,self.auxiliary_internal)
        if not all(np.isfinite(p) and p>=0 for p in pairs):
            raise ValueError('Specify nonnegative finite optical decay rates in GHz')
        if min(self.carrier_external+self.carrier_internal,self.auxiliary_external+self.auxiliary_internal)<=0:
            raise ValueError('Both resonance families need positive total linewidth')


def scattering(detuning,lower_offset,upper_offset,lower_g,upper_g,rates):
    """Steady photon-flux scattering in e^-iωt; offsets are quasifrequency pole positions."""
    scan=np.asarray(detuning,float)
    carrier=.5*(rates.carrier_external+rates.carrier_internal)-1j*scan
    side=.5*(rates.auxiliary_external+rates.auxiliary_internal)
    lower=side-1j*(scan-lower_offset)
    upper=side-1j*(scan-upper_offset)
    drive=np.sqrt(rates.carrier_external)
    aux=np.sqrt(rates.auxiliary_external)
    intracavity=drive/(carrier+abs(lower_g)**2/lower+abs(upper_g)**2/upper)
    a_lower=-1j*lower_g*intracavity/lower
    a_upper=-1j*upper_g*intracavity/upper
    out_parent=1.-drive*intracavity
    out_lower=-aux*a_lower
    out_upper=-aux*a_upper
    dissipated=(rates.carrier_internal*abs(intracavity)**2+
                rates.auxiliary_internal*(abs(a_lower)**2+abs(a_upper)**2))
    diag=[-.5j*(rates.carrier_external+rates.carrier_internal),
          lower_offset-.5j*(rates.auxiliary_external+rates.auxiliary_internal),
          upper_offset-.5j*(rates.auxiliary_external+rates.auxiliary_internal)]
    h=np.diag(np.array(diag,complex))
    h[1,0],h[0,1]=lower_g,np.conj(lower_g)
    h[2,0],h[0,2]=upper_g,np.conj(upper_g)
    return {'carrier':out_parent,'stokes':out_lower,'anti_stokes':out_upper,
            'conserved_action_closure':1.-abs(out_parent)**2-abs(out_lower)**2-abs(out_upper)**2-dissipated,
            'optical_poles_GHz':np.linalg.eigvals(h)}


def order_couplings(signed,propagation_sign,delta_beta,q,active,length,load):
    """Use both actual harmonic contractions, then apply signed longitudinal mismatch."""
    if propagation_sign not in (1,-1) or not 0<active<length or load<0:
        raise ValueError('Use a signed propagating input and positive finite section lengths')
    lower_plus=complex(*signed['forward_stokes_negative_Omega']['g_GHz_local_sum'])
    lower_minus=complex(*signed['backward_stokes_by_time_reversal']['g_GHz_local_sum'])
    minus=1 if propagation_sign==1 else -1
    g_lower,g_upper=(lower_plus,lower_minus.conjugate()) if minus==1 else (lower_minus,lower_plus.conjugate())
    dlow=propagation_sign*delta_beta+q
    dhigh=propagation_sign*delta_beta-q
    scale=load*active/length
    return (g_lower*np.sinc(dlow*active/(2*np.pi))*scale,
            g_upper*np.sinc(dhigh*active/(2*np.pi))*scale,
            dlow,dhigh)


if __name__=='__main__':
    # Fabricated values exercise the action balance and the sign map.
    rates=OpticalRates(.35,.35,.08,.12)
    delta=np.linspace(-1.5,1.5,31)
    no_drive=scattering(delta,.04,-5.96,0j,0j,rates)
    assert abs(no_drive['carrier'][15])<1e-14
    assert np.max(abs(no_drive['stokes']))==np.max(abs(no_drive['anti_stokes']))==0.
    driven=scattering(delta,.04,-5.96,.21+.14j,-.13+.011j,rates)
    assert np.max(abs(driven['conserved_action_closure']))<9e-16
    assert max(driven['optical_poles_GHz'].imag)<0
    toy={'forward_stokes_negative_Omega':{'g_GHz_local_sum':[1.2,.1]},
         'backward_stokes_by_time_reversal':{'g_GHz_local_sum':[1.1,-.2]}}
    up,down,ql,qh=order_couplings(toy,1,.3,-.3,80.,200.,1.)
    assert ql==0. and qh==.6 and abs(up)>abs(down)*10
