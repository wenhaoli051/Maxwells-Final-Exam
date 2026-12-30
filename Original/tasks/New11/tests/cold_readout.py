"""Check complex passive fields with a transfer computation independent of Meep."""

import numpy as np


WIDTH = 10.
RESOLUTION = 240
COURANT = .5
AIR_PLANES = (-5.70,-5.55)
FREQUENCY = np.linspace(1/.855,1/.795,241)
REFLECTION_GRID_OFFSET_HALF_CELLS = 1


def rms(value):
    return float(np.sqrt(np.mean(abs(value)**2)))


def transfer(n,eps,planes):
    """Propagate E on its own scalar Yee nodes, with outgoing exact numerical air waves."""
    dx = 1./RESOLUTION
    r = 2./COURANT*np.sin(np.pi*FREQUENCY*COURANT*dx)
    air = np.exp(2j*np.arcsin(r/2.))
    field_incident,field_incident_left = np.ones_like(air),air.conjugate()
    field_reflected,field_reflected_left = np.ones_like(air),air
    for epsilon in eps:
        factor = 2. - epsilon*r*r
        field_incident,field_incident_left = factor*field_incident-field_incident_left,field_incident
        field_reflected,field_reflected_left = factor*field_reflected-field_reflected_left,field_reflected
    face_r = (air*field_incident_left-field_incident)/(field_reflected-air*field_reflected_left)
    transmitted = (field_incident_left+face_r*field_reflected_left)/air**len(n)
    nominal = np.asarray([face_r*air**round(2*(-WIDTH/2-z)*RESOLUTION) for z in planes])
    calibrated = nominal*air**REFLECTION_GRID_OFFSET_HALF_CELLS
    return calibrated,transmitted,nominal


def continuum(profile):
    """Compute continuum reflection at the fixed monitor planes and vacuum-normalized t."""
    wavenumber = 2*np.pi*FREQUENCY
    unit = np.ones_like(wavenumber,dtype=complex)
    e_in,h_in,e_out,h_out = unit,unit,unit,-unit
    for layer in profile:
        angle = wavenumber*layer*WIDTH/len(profile)
        c,s = np.cos(angle),1j*np.sin(angle)
        e_in,h_in = c*e_in+s*h_in/layer,s*layer*e_in+c*h_in
        e_out,h_out = c*e_out+s*h_out/layer,s*layer*e_out+c*h_out
    face_r = (h_in-e_in)/(e_out-h_out)
    reflection = np.asarray([face_r*np.exp(2j*wavenumber*(-WIDTH/2-plane)) for plane in AIR_PLANES])
    return reflection,(e_in+face_r*e_out)*np.exp(-1j*wavenumber*WIDTH)


def check(index,data):
    if not np.array_equal(FREQUENCY,data['frequency']):
        raise ValueError('Unexpected registered frequencies')
    model = np.repeat(index**2,round(WIDTH*RESOLUTION/len(index)))
    eps = np.r_[1.,model,1.]
    eps = (eps[:-1]+eps[1:])*.5
    measurement,blank = [data[k] for k in ('raw_Ex_Hy','blank_Ex_Hy')]
    if (abs(blank)<1.e-7).any():
        raise ValueError('The raw vacuum field does not support robust passive normalization')
    reflected = (measurement[:2]-blank[:2])/blank[:2]
    reflected[:,1] *= -1
    transmitted = measurement[2]/blank[2]
    wanted_r,wanted_t,unshifted_r = transfer(model,eps,AIR_PLANES)
    continuum_r,continuum_t = continuum(index)
    return {'installed_epsilon_max_abs_error':float(np.max(abs(data['epsilon_Ex']-eps))),
            'matching_raw_normalization_max_error':max(float(np.max(abs(reflected-data['reflection_E_H']))),
                                                       float(np.max(abs(transmitted-data['transmission_E_H'])))),
            'meep_to_discrete_reflection_rms':rms(reflected-wanted_r[:,None,:]),
            'meep_to_unshifted_discrete_reflection_rms':rms(reflected-unshifted_r[:,None,:]),
            'meep_to_discrete_transmission_rms':rms(transmitted-wanted_t[None,:]),
            'reflected_eh_rms':rms(reflected[:,0]-reflected[:,1]),
            'transmitted_eh_rms':rms(transmitted[0]-transmitted[1]),
            'lossless_power_balance_max_abs':float(np.max(abs(abs(reflected)**2+abs(transmitted)**2-1.))),
            'meep_to_continuum_reflection_rms_reported':rms(reflected-continuum_r[:,None,:]),
            'meep_to_continuum_transmission_rms_reported':rms(transmitted-continuum_t[None,:])}
