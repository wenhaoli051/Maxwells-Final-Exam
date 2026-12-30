"""Measure Q11 evanescent reflection against a homogeneous incident reference."""

import meep as mp
import numpy as np

from meep_reflection import CELL_HEIGHT, PML, SOURCE_Y, geometry, project


Y = .39
DEGREES = np.arange(-3,4)


def observe(spec, design, f, theta, resolution):
    period = spec['period']
    kx = f*np.sin(np.deg2rad(theta))
    def collect(structure):
        source = mp.Source(mp.GaussianSource(f, fwidth=.28), mp.Ez, center=mp.Vector3(0,SOURCE_Y),
                           size=mp.Vector3(period), amp_func=lambda r: complex(np.exp(2j*np.pi*kx*r.x)))
        sim = mp.Simulation(cell_size=mp.Vector3(period,CELL_HEIGHT), dimensions=2,
                            resolution=resolution, geometry=structure, sources=[source], k_point=mp.Vector3(kx),
                            force_complex_fields=True, eps_averaging=True,
                            boundary_layers=[mp.PML(PML,direction=mp.Y)])
        try:
            monitor = sim.add_dft_fields([mp.Ez], f, 0, 1, center=mp.Vector3(0,Y),
                                         size=mp.Vector3(period), decimation_factor=1)
            sim.run(until_after_sources=mp.stop_when_dft_decayed(tol=1e-8,minimum_run_time=38,
                                                                 maximum_run_time=170))
            return project(sim,monitor,period,kx,DEGREES)
        finally:
            sim.reset_meep()

    incident = collect([])
    total = collect(geometry(spec,design,0.))
    ref = spec['substrate']['thickness'] + spec['ridges']['height']
    ky0 = np.sqrt(f*f-kx*kx)
    top_incident = incident[3]*np.exp(2j*np.pi*ky0*(Y-ref))
    if abs(top_incident) < 1e-12:
        raise RuntimeError('Missing nominal incident reference')
    scattered = (total-incident)/top_incident
    return [[float(x.real),float(x.imag)] for x in scattered]
