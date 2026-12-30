"""Full-wave Floquet coefficients of a finite-width reactive-ridge metagrating."""

import argparse
import json
from pathlib import Path

import meep as mp
import numpy as np

from modal_prefit import diffraction_orders

CELL_HEIGHT = 3.2
PML = .40
SOURCE_Y = .90
MONITOR_Y = (.62, .74)


def block(material, x, y, width, height):
    return mp.Block(material=material, center=mp.Vector3(x, y), size=mp.Vector3(width, height, mp.inf))


def geometry(spec, design, linewidth_bias, bare_pec=False):
    if design is None and not bare_pec:
        return []
    ground = [block(mp.metal, 0, -CELL_HEIGHT / 4, mp.inf, CELL_HEIGHT / 2)]
    if bare_pec:
        return ground
    substrate, ridges = spec["substrate"], spec["ridges"]
    base, height = substrate["thickness"], ridges["height"]
    substrate_material = mp.Medium(epsilon=substrate["epsilon"])
    ridge_material = mp.Medium(epsilon=ridges["epsilon"])
    return ground + [block(substrate_material, 0, base / 2, mp.inf, base)] + [
        block(ridge_material, row["center"], base + height / 2, row["width"] + linewidth_bias, height)
        for row in design["ridges"]
    ]


def project(sim, monitor, period, kx, orders):
    xs, _, _, weights = sim.get_array_metadata(dft_cell=monitor)
    xs = np.asarray(xs).reshape(-1)
    weights = np.asarray(weights).reshape(-1)
    field = np.asarray(sim.get_dft_array(monitor, mp.Ez, 0)).reshape(-1)
    if not (field.shape == weights.shape == xs.shape):
        raise RuntimeError("Floquet field and cubature coordinate grids differ")
    phases = np.exp(-2j * np.pi * (kx + orders[:, None] / period) * xs)
    return phases @ (weights * field) / weights.sum()


def run(spec, physical_geometry, frequency, kx, orders, resolution, input_data=None):
    period = spec["period"]
    source = mp.Source(mp.GaussianSource(frequency, fwidth=.28),
                       component=mp.Ez, center=mp.Vector3(0, SOURCE_Y), size=mp.Vector3(period),
                       amp_func=lambda r: complex(np.exp(2j * np.pi * kx * r.x)))
    sim = mp.Simulation(cell_size=mp.Vector3(period, CELL_HEIGHT), dimensions=2,
                        resolution=resolution, geometry=physical_geometry, sources=[source],
                        k_point=mp.Vector3(kx), force_complex_fields=True, eps_averaging=True,
                        boundary_layers=[mp.PML(PML, direction=mp.Y)])
    try:
        monitors = [sim.add_dft_fields([mp.Ez], frequency, 0, 1, center=mp.Vector3(0, y),
                                       size=mp.Vector3(period), decimation_factor=1)
                    for y in MONITOR_Y]
        flux = sim.add_flux(frequency, 0, 1, mp.FluxRegion(
            center=mp.Vector3(0, MONITOR_Y[0]), size=mp.Vector3(period), direction=mp.Y))
        if input_data is not None:
            sim.load_minus_flux_data(flux, input_data)
        sim.run(until_after_sources=mp.stop_when_dft_decayed(tol=1e-8, minimum_run_time=38,
                                                             maximum_run_time=170))
        fields = np.array([project(sim, mon, period, kx, orders) for mon in monitors])
        saved_flux = sim.get_flux_data(flux) if input_data is None else None
        return fields, float(mp.get_fluxes(flux)[0]), saved_flux
    finally:
        sim.reset_meep()


def incident_reference(spec, frequency, angle_deg, resolution):
    kx, orders, ky = diffraction_orders(spec["period"], frequency, angle_deg)
    fields, incident_flux, data = run(spec, [], frequency, kx, orders, resolution)
    zero = int(np.flatnonzero(orders == 0)[0])
    if incident_flux >= -1e-12 or np.min(np.abs(fields[:, zero])) < 1e-12:
        raise RuntimeError("vacuum incident source produced no downward flux")
    if np.max(np.abs(np.delete(fields, zero, axis=1))) > .01 * np.min(np.abs(fields[:, zero])):
        raise RuntimeError("vacuum incident source contained unintended propagating orders")
    return kx, orders, ky, fields, incident_flux, data


def measure(spec, design, frequency, angle_deg, linewidth_bias, resolution, *, reference=None, bare_pec=False):
    if reference is None:
        reference = incident_reference(spec, frequency, angle_deg, resolution)
    kx, orders, ky, incident, incident_flux, data = reference
    zero = int(np.flatnonzero(orders == 0)[0])
    structure = geometry(spec, design, linewidth_bias, bare_pec)
    total, reflected_flux, _ = run(spec, structure, frequency, kx, orders, resolution, data)
    phase = np.exp(-2j * np.pi * (ky + ky[zero]) * (np.array(MONITOR_Y)[:, None] - spec["reference_y"]))
    r = (total - incident) / incident[:, zero, None] * phase
    amplitude = r.mean(axis=0)
    power = np.abs(amplitude)**2 * ky / ky[zero]
    phase_deg = float(np.rad2deg(np.angle(amplitude[-1] * amplitude[0].conjugate())))
    return {"orders": orders.tolist(), "r": [[float(v.real), float(v.imag)] for v in amplitude],
            "power": power.tolist(), "phase_deg": phase_deg,
            "independent_flux": float(reflected_flux / -incident_flux),
            "max_two_plane_mismatch": float(np.max(np.abs(r[0] - r[1])))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design", type=Path)
    parser.add_argument("--frequency", type=float, default=1.0)
    parser.add_argument("--angle", type=float, default=7.0)
    parser.add_argument("--linewidth", type=float, default=0.0)
    parser.add_argument("--resolution", type=int, default=45)
    args = parser.parse_args()
    spec = json.loads(Path(__file__).with_name("spec.json").read_bytes())
    design = json.loads(args.design.read_bytes())
    mp.verbosity(0)
    print(json.dumps(measure(spec, design, args.frequency, args.angle, args.linewidth, args.resolution),
                     indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
