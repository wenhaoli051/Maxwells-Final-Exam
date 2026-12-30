"""Measure all requested near and far Floquet coefficients in the same Meep run."""

import numpy as np
import meep as mp

from meep_reflection import CELL_HEIGHT, PML, SOURCE_Y, geometry, project


PLANES=np.array([.39,.44,.62,.74])
ORDERS=np.arange(-3,4)


def encode(values):
    return np.stack((values.real,values.imag),axis=-1).tolist()


def acquire(spec,objects,resolution,flux_reference):
    period=spec['period']
    kx=np.sin(np.deg2rad(7.))
    source=mp.Source(mp.GaussianSource(1.,width=.28),mp.Ez,center=mp.Vector3(0,SOURCE_Y),
                     size=mp.Vector3(period),amp_func=lambda p:complex(np.exp(2j*np.pi*kx*p.x)))
    sim=mp.Simulation(cell_size=mp.Vector3(period,CELL_HEIGHT),dimensions=2,resolution=resolution,
                      geometry=objects,sources=[source],k_point=mp.Vector3(kx),force_complex_fields=True,
                      eps_averaging=True,boundary_layers=[mp.PML(PML,direction=mp.Y)])
    try:
        monitors=[sim.add_dft_fields([mp.Ez],1.,0.,1,center=mp.Vector3(0,y),size=mp.Vector3(period),
                                    decimation_factor=1) for y in PLANES]
        flux=sim.add_flux(1.,0.,1,mp.FluxRegion(center=mp.Vector3(0,.62),size=mp.Vector3(period),direction=mp.Y))
        if flux_reference is not None:
            sim.load_minus_flux_data(flux,flux_reference)
        sim.run(until_after_sources=mp.stop_when_dft_decayed(tol=1e-8,minimum_run_time=38,maximum_run_time=170))
        values=np.array([project(sim,monitor,period,kx,ORDERS) for monitor in monitors])
        coords=[]
        for monitor in monitors:
            xs,ys,_,weights=sim.get_array_metadata(dft_cell=monitor)
            coords.append((np.asarray(xs),np.asarray(ys),np.asarray(weights)))
        return values,float(mp.get_fluxes(flux)[0]),(sim.get_flux_data(flux) if flux_reference is None else None),coords
    finally:
        sim.reset_meep()


def measure_registered(spec,design,resolution):
    vacuum,incident,reference_flux,coords=acquire(spec,[],resolution,None)
    device,reflected,_,new_coords=acquire(spec,geometry(spec,design,0.),resolution,reference_flux)
    if not (incident<0 and np.isfinite(vacuum).all() and np.isfinite(device).all() and min(abs(vacuum[:,3]))>1e-12):
        raise RuntimeError('Incident or device DFT fields are invalid')
    if any(not np.array_equal(left,right) for a,b in zip(coords,new_coords,strict=True)
           for left,right in zip(a,b,strict=True)):
        raise RuntimeError('Vacuum and device DFT quadrature and coordinates differ')
    kx=np.sin(np.deg2rad(7.))
    qy=np.lib.scimath.sqrt(1-(kx+ORDERS/spec['period'])**2)
    ref,top=spec['reference_y'],spec['substrate']['thickness']+spec['ridges']['height']
    incoming=vacuum[:,3]*np.exp(2j*np.pi*qy[3]*(PLANES-ref))
    scattered=(device-vacuum)/incoming[:,None]
    propagated=scattered*np.exp(-2j*np.pi*(PLANES-ref)[:,None]*qy[None,:])
    far=propagated[2:,2:5].mean(axis=0)
    near=scattered[0]*np.exp(-2j*np.pi*qy[3]*(ref-top))
    expected=scattered[:-1]*np.exp(2j*np.pi*np.diff(PLANES)[:,None]*qy[None,:])
    power=np.abs(far)**2*qy[2:5].real/qy[3].real
    return {'resolution':resolution,'orders':[-1,0,1],'r':encode(far),
            'power':power.tolist(),'phase_deg':float(np.rad2deg(np.angle(far[2]*far[0].conjugate()))),
            'independent_flux':float(reflected/-incident),
            'max_two_plane_mismatch':float(np.max(abs(propagated[2,2:5]-propagated[3,2:5]))),
            'near_orders':ORDERS.tolist(),'near_scattered':encode(near),'planes_y':PLANES.tolist(),
            'max_all_order_transfer':float(np.max(abs(scattered[1:]-expected)))}
