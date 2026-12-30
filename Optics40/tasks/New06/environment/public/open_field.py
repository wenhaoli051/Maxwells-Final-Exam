"""Geometry-driven, axially invariant vector Meep calculation for any fibre proposal."""

import time

import meep as mp
import numpy as np


EXCITATION=(('Ex',.39,.13,1.),('Ey',-.29,.45,.73j),('Ez',-.52,-.24,.55-.18j))
WINDOWS=(170.,620.,170.)
PHYSICAL_RADIUS=11.70


def measure(mode,dielectric,weights,x,y,core_radius,outer_radius):
    energy=weights*(dielectric*np.sum(abs(mode[...,:3])**2,axis=-1)+np.sum(abs(mode[...,3:])**2,axis=-1))
    flux=.5*weights*np.real(mode[...,0]*mode[...,4].conj()-mode[...,1]*mode[...,3].conj())
    radial=np.hypot(x[:,None],y[None,:])
    all_space=radial<outer_radius
    core=radial<core_radius
    ring=all_space&(radial>outer_radius-1.7)
    window=float(energy[all_space].sum())
    if not window>0:
        raise ValueError('Insufficient field within the physical window')
    return {'window_energy':window,'core_energy':float(energy[core].sum()),
            'core_total_fraction':float(energy[core].sum()/window),
            'outer_total_fraction':float(energy[ring].sum()/window),
            'signed_axial_power':float(flux[all_space].sum())}


def open_field(polygons,beta,source_frequency,sim_radius,core_radius,resolution=22):
    if not 1.2<source_frequency<2.2 or resolution not in (22,30):
        raise ValueError('Choose a bounded positive normalized source frequency and a declared grid')
    physical_radius=PHYSICAL_RADIUS
    if sim_radius>=physical_radius:
        raise ValueError('Outside the finite cross-section monitoring radius')
    side=2*physical_radius+3.0
    side=2*round(side*resolution/2)/resolution
    geometry=[mp.Prism([mp.Vector3(*p) for p in polygon],height=mp.inf,material=mp.air) for polygon in polygons]
    sources=[]
    probes=[]
    for var,x,y,amp in EXCITATION:
        coordinate=mp.Vector3(x,y)
        comp=getattr(mp,var)
        sources.append(mp.Source(mp.GaussianSource(source_frequency,fwidth=.040),comp,center=coordinate,amplitude=amp))
        probes.append((var,mp.Harminv(comp,coordinate,source_frequency,.055)))
    sim=mp.Simulation(cell_size=mp.Vector3(side,side),resolution=resolution,dimensions=2,geometry=geometry,
                      default_material=mp.Medium(epsilon=2.10),sources=sources,
                      boundary_layers=[mp.PML(1.32)],k_point=mp.Vector3(0,0,beta),
                      kz_2d='complex',force_complex_fields=True,eps_averaging=True)
    region=mp.Volume(center=mp.Vector3(),size=mp.Vector3(2*physical_radius,2*physical_radius))
    channels=(mp.Ex,mp.Ey,mp.Ez,mp.Hx,mp.Hy,mp.Hz)
    geometry_data={}
    snapshots=[]
    records=[]

    def snapshot(state):
        x,y,_,w=state.get_array_metadata(vol=region)
        eps=state.get_array(vol=region,component=mp.Dielectric).real
        field=np.stack([state.get_array(vol=region,component=c,cmplx=True) for c in channels],axis=-1)
        if w.shape!=eps.shape or eps.shape!=field.shape[:2] or not np.isfinite(field).all():
            raise ValueError('Staggered observations did not map onto a common six-field grid')
        if not geometry_data:
            geometry_data.update(x=x,y=y,weights=w,dielectric=eps)
        elif not (np.array_equal(geometry_data['x'],x) and np.array_equal(geometry_data['y'],y)):
            raise ValueError('The common observation grid unexpectedly changed')
        snapshots.append(field)
        records.append({'time':float(state.meep_time()),**measure(field,eps,w,x,y,core_radius,physical_radius)})

    read=mp.at_end(mp.synchronized_magnetic(snapshot))
    started=time.monotonic()
    try:
        sim.run(read,until_after_sources=WINDOWS[0])
        sim.run(read,*(probe for _,probe in probes),until=WINDOWS[1])
        sim.run(read,until=WINDOWS[2])
    finally:
        sim.reset_meep()
    spectra={}
    for name,probe in probes:
        spectrum=[]
        for mode in probe.modes:
            amp=complex(mode.amp)
            values=[float(mode.freq),float(mode.decay),float(abs(mode.err)),float(amp.real),float(amp.imag)]
            if np.isfinite(values).all():
                spectrum.append(values)
        spectra[name]=spectrum
    return {'wall_s':time.monotonic()-started,'recorded_windows':records,'probe_spectrum':spectra,
            'source_frequency':source_frequency,'beta':beta,'resolution':resolution,
            'physical_radius':physical_radius,'cell_side':side}, {**geometry_data,'fields':np.asarray(snapshots)}
