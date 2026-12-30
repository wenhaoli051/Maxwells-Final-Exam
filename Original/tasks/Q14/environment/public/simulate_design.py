"""Public Optiland evaluation of one candidate prescription. Contains no lens seed."""

import argparse
import hashlib
from importlib.metadata import version
import json
import math
import os
from pathlib import Path
import stat
import sys

import numpy as np
from optiland import backend
from optiland.materials.base import BaseMaterial
from optiland.optic import Optic
from optiland.physical_apertures.radial import RadialAperture


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from validate_prescription import object_with_unique_keys, reject_constant, validate


class CatalogGlass(BaseMaterial):
    def __init__(self, name, glass):
        super().__init__()
        self.name = name
        self.b = np.asarray(glass["B"])
        self.c = np.asarray(glass["C_um2"])

    def _calculate_n(self, wavelength, **_):
        wave2 = np.asarray(wavelength, dtype=float)[..., None] ** 2
        return np.sqrt(1 + np.sum(self.b * wave2 / (wave2 - self.c), axis=-1))

    def _calculate_k(self, wavelength, **_):
        return np.zeros_like(wavelength, dtype=float)

    def _cache_state(self):
        return ()

    def to_dict(self):
        return {"name": self.name, "B": self.b.tolist(), "C_um2": self.c.tolist()}

    @classmethod
    def from_dict(cls, data):
        return cls(data["name"], data)


def load(path, spec):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > 32768:
            raise ValueError("candidate must be a regular file of at most 32768 bytes")
        blob = stream.read(32769)
    if len(blob) > 32768:
        raise ValueError("candidate exceeded 32768 bytes")
    raw = json.loads(blob, object_pairs_hook=object_with_unique_keys, parse_constant=reject_constant)
    validate(raw, spec)
    return raw, hashlib.sha256(blob).hexdigest()


def build(raw, spec, waves):
    optic = Optic(name="Q14 submitted triplet")
    optic.surfaces.add(index=0, radius=np.inf, thickness=np.inf)
    gaps = raw["gaps_mm"]
    vertices = np.r_[0.0, np.cumsum(gaps)]
    stop = raw["stop"]
    stop_after = int(stop["after_surface"]) - 1
    stop_radius = stop["semi_diameter_mm"]
    glasses = [CatalogGlass(name, spec["glass_catalog"][name]) for name in raw["glass"]]
    surfaces = []
    index = 1
    for i, row in enumerate(raw["surfaces"]):
        next_vertex = vertices[i+1] if i < 5 else spec["sensor_z_mm"]
        thickness = (stop["z_mm"] if i == stop_after else next_vertex) - vertices[i]
        radius = row["radius_mm"] if row["radius_mm"] is not None else np.inf
        conic = row.get("conic", 0)
        a4, a6 = row.get("a4_per_mm3", 0), row.get("a6_per_mm5", 0)
        shape = {"surface_type": "even_asphere", "conic": conic,
                 "coefficients": [0.0, a4, a6]} if conic or a4 or a6 else {}
        optic.surfaces.add(index=index, radius=radius, thickness=float(thickness),
                           material=glasses[i // 2] if i % 2 == 0 else "air", **shape)
        surfaces.append(index)
        index += 1
        if i == stop_after:
            optic.surfaces.add(index=index, radius=np.inf, material="air", is_stop=True,
                               thickness=float(next_vertex - stop["z_mm"]), aperture=RadialAperture(stop_radius))
            index += 1
    optic.surfaces.add(index=index)
    optic.set_aperture(aperture_type="float_by_stop_size", value=2 * stop_radius)
    optic.fields.set_type("angle")
    optic.fields.add(y=0.0)
    optic.fields.add(y=float(spec["max_field_deg"]))
    for wave in waves:
        optic.wavelengths.add(float(wave), is_primary=math.isclose(wave * 1000, spec["reference_wavelength_nm"], rel_tol=1e-10))
    optic.ray_tracer.set_aiming("iterative", max_iter=12, tol=1e-7)
    return optic, surfaces


def trace(raw, spec):
    waves = np.asarray(spec["design_wavelengths_nm"]) * 1e-3
    fields = np.asarray(spec["fields_deg"])
    backend.set_backend("numpy")
    optic, indices = build(raw, spec, waves)
    angles = np.arange(12) * 2 * np.pi / 12
    radius = np.array([.45, .80, .96])
    px = np.r_[0.0, (radius[:, None] * np.cos(angles)).ravel()]
    py = np.r_[0.0, (radius[:, None] * np.sin(angles)).ravel()]
    rows = []
    for wave in waves:
        for angle in fields:
            normalized_field = np.full(len(px), angle / spec["max_field_deg"])
            ray = optic.trace_generic(np.zeros(len(px)), normalized_field, px, py, float(wave))
            points = np.column_stack((ray.x, ray.y))
            passed = np.all(np.isfinite(points), axis=1) & (np.asarray(ray.i) > 0)
            for index, surface in zip(indices, raw["surfaces"]):
                hit = optic.surfaces[index]
                passed &= np.hypot(hit.x, hit.y) <= surface["semi_diameter_mm"] + 1e-8
            accepted = points[passed]
            center = accepted.mean(axis=0) if len(accepted) else None
            spot = float(np.sqrt(np.mean(np.sum((accepted-center)**2, axis=1)))) if len(accepted) else None
            rows.append({"field_deg": float(angle), "wavelength_nm": float(wave * 1000),
                         "rays_sampled": len(px), "rays_through_clear_apertures": len(accepted),
                         "centroid_mm": center.tolist() if center is not None else None, "geometric_rms_mm": spot})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", nargs="?", default="prescription.json", choices=("prescription.json", "prescription.next.json"))
    args = parser.parse_args()
    spec = json.loads((HERE / "spec.json").read_bytes())
    raw, digest = load(Path("/app/submission") / args.candidate, spec)
    rows = trace(raw, spec)
    print(json.dumps({"schema": "q14-optiland-public-trace-v1", "solver": "Optiland", "solver_version": version("optiland"),
                      "candidate_sha256": digest, "sensor_z_mm": spec["sensor_z_mm"], "fields": rows, "field_wavelength_combinations": len(rows)}, allow_nan=False))


if __name__ == "__main__":
    main()
