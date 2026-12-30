"""Independent sequential and scalar-diffraction verification of a Q14 prescription."""

import argparse
from copy import copy
from dataclasses import dataclass
from importlib.metadata import version
import json
import math
from pathlib import Path

import numpy as np
from rayoptics.elem.profiles import EvenPolynomial, Spherical
from rayoptics.elem.surface import Surface
from rayoptics.raytr.raytrace import trace_raw
from rayoptics.raytr.traceerror import TraceError
from scipy.optimize import root
from scipy.spatial import Delaunay, QhullError


SCHEMA = "q14-verification-v1"
IDENTITY = np.eye(3)


class InvalidPrescription(ValueError):
    """The submitted prescription does not satisfy the physical input contract."""


class InvalidOptics(ValueError):
    """The submitted optical system cannot furnish the requested field evidence."""


def number(value, label):
    if isinstance(value, bool) or not isinstance(value, (float, int)):
        raise InvalidPrescription(f"{label} must be a finite real number")
    try:
        value = float(value)
    except OverflowError:
        raise InvalidPrescription(f"{label} must be a finite real number") from None
    if not math.isfinite(value):
        raise InvalidPrescription(f"{label} must be a finite real number")
    return value


def bounded(value, low, high, label):
    value = number(value, label)
    if not low <= value <= high:
        raise InvalidPrescription(f"{label} outside [{low:g}, {high:g}]")
    return value


def index_at(catalog_entry, wavelength_nm):
    squared_um = (wavelength_nm / 1000) ** 2
    b = np.asarray(catalog_entry["B"], dtype=float)
    c = np.asarray(catalog_entry["C_um2"], dtype=float)
    return math.sqrt(1 + np.sum(b * squared_um / (squared_um - c)))


@dataclass
class Face:
    surface: Surface
    vertex: np.ndarray
    frame: np.ndarray
    aperture: float
    curvature: float
    glass_after: str | None
    index_delta: float = 0.0


@dataclass
class Prescription:
    faces: list[Face]
    stop_index: int
    sensor_z: float
    clearance: float

    def indices(self, spec, wavelength):
        return [
            1.0 if face.glass_after is None else
            index_at(spec["glass_catalog"][face.glass_after], wavelength) + face.index_delta
            for face in self.faces
        ]


def read_prescription(raw, spec):
    if not isinstance(raw, dict) or raw.get("schema") != "q14_prescription_v1":
        raise InvalidPrescription("wrong prescription schema")
    surfaces, gaps, glasses = (raw.get(key) for key in ("surfaces", "gaps_mm", "glass"))
    if not all(isinstance(items, list) and len(items) == length
               for items, length in ((surfaces, 6), (gaps, 5), (glasses, 3))):
        raise InvalidPrescription("expected six surfaces, five gaps, and three glasses")
    if not all(isinstance(glass, str) and glass in spec["glass_catalog"] for glass in glasses):
        raise InvalidPrescription("unknown glass name")
    bounds = spec["geometry"]
    gap_keys = ("glass_vertex_thickness_mm", "air_vertex_gap_mm")
    spacings = np.array([bounded(gap, *bounds[gap_keys[i % 2]], "vertex spacing")
                         for i, gap in enumerate(gaps)])
    vertices = np.r_[0, np.cumsum(spacings)]
    sensor_z = float(spec["sensor_z_mm"])
    if vertices[-1] >= sensor_z or vertices[-1] > bounds["max_lens_vertex_track_mm"]:
        raise InvalidPrescription("lens vertex track exceeds the allowed distance")
    faces = []
    for i, (description, vertex) in enumerate(zip(surfaces, vertices)):
        if not isinstance(description, dict) or "radius_mm" not in description:
            raise InvalidPrescription(f"surface {i + 1} must include radius_mm")
        radius = description["radius_mm"]
        if radius is not None and abs(number(radius, "radius")) < bounds["min_abs_radius_mm"]:
            raise InvalidPrescription("nonplanar radius magnitude is below the allowed minimum")
        cv = 0.0 if radius is None else 1 / float(radius)
        aperture = bounded(description.get("semi_diameter_mm"), *bounds["clear_semidiameter_mm"],
                           "surface semi diameter")
        conic = bounded(description.get("conic", 0), *bounds["conic"], "conic")
        a4_max, a6_max = (bounds[key] for key in ("max_abs_a4_per_mm3", "max_abs_a6_per_mm5"))
        a4 = bounded(description.get("a4_per_mm3", 0), -a4_max, a4_max, "A4")
        a6 = bounded(description.get("a6_per_mm5", 0), -a6_max, a6_max, "A6")
        if 1 - (1 + conic) * (cv * aperture) ** 2 <= 1e-12:
            raise InvalidPrescription(f"surface {i + 1} sag is singular within the clear aperture")
        profile = (EvenPolynomial(c=cv, cc=conic, coefs=[0.0, a4, a6])
                   if conic or a4 or a6 else Spherical(c=cv))
        faces.append(Face(Surface(profile=profile, interact_mode="transmit"),
                          np.array([0.0, 0.0, vertex]), IDENTITY, aperture, cv,
                          glasses[i // 2] if i % 2 == 0 else None))
    stop = raw.get("stop")
    if not isinstance(stop, dict) or stop.get("after_surface") not in (2, 4):
        raise InvalidPrescription("the stop must be between two elements")
    stop_index = int(stop["after_surface"])
    stop_z = number(stop.get("z_mm"), "stop vertex")
    if not vertices[stop_index - 1] < stop_z < vertices[stop_index]:
        raise InvalidPrescription("the stop vertex lies outside its declared air gap")
    stop_aperture = bounded(stop.get("semi_diameter_mm"), *bounds["stop_semidiameter_mm"], "stop semi diameter")
    refracting_clearance = min_surface_clearance(faces)
    faces.insert(stop_index, plane(stop_z, stop_aperture))
    plane_clearance = min_surface_clearance(faces + [plane(sensor_z, faces[-1].aperture)])
    if refracting_clearance < bounds["min_surface_clearance_mm"] or plane_clearance <= 1e-8:
        raise InvalidPrescription("insufficient physical clearance between surfaces or at the stop/sensor")
    return Prescription(faces, stop_index, sensor_z, refracting_clearance)


def min_surface_clearance(faces):
    clearances = []
    for first, second in zip(faces[:-1], faces[1:]):
        radii = np.linspace(0, min(first.aperture, second.aperture), 257)
        clearances.append(min(second.vertex[2] + second.surface.profile.sag(r, 0.0)
                              - first.vertex[2] - first.surface.profile.sag(r, 0.0) for r in radii))
    return min(clearances)


def plane(z, aperture=math.inf):
    return Face(Surface(profile=Spherical(c=0.0), interact_mode="dummy"),
                np.array([0.0, 0.0, z]), IDENTITY, aperture, 0.0, None)


def element_rotation(angles):
    ax, ay = np.radians(angles)
    cx, sx = math.cos(ax), math.sin(ax)
    cy, sy = math.cos(ay), math.sin(ay)
    return np.array([[cy, sy * sx, sy * cx], [0.0, cx, -sx], [-sy, cy * sx, cy * cx]])


def perturbed(prescription, change):
    # The trusted perturbation cases encode signed relative radius changes.
    radius_delta = np.asarray(change.get("radius_scale", np.zeros(6)), dtype=float)
    gap_delta = np.asarray(change.get("gap_delta_mm", np.zeros(5)), dtype=float)
    index_delta = np.asarray(change.get("glass_index_delta", np.zeros(3)), dtype=float)
    decenter = np.asarray(change.get("element_decenter_mm", np.zeros((3, 2))), dtype=float)
    tilt = np.asarray(change.get("element_tilt_deg", np.zeros((3, 2))), dtype=float)
    for array, shape in zip((radius_delta, gap_delta, index_delta, decenter, tilt),
                            ((6,), (5,), (3,), (3, 2), (3, 2))):
        if array.shape != shape or not np.isfinite(array).all():
            raise ValueError("malformed trusted tolerance case")
    if np.any(abs(radius_delta) >= 1):
        raise ValueError("radius_scale must specify a signed fractional change in (-1, 1)")
    nominal_faces = [face for i, face in enumerate(prescription.faces) if i != prescription.stop_index]
    vertices = np.array([face.vertex[2] for face in nominal_faces]) + np.r_[0.0, np.cumsum(gap_delta)]
    if float(change.get("sensor_shift_mm", 0.0)) != 0:
        raise ValueError("the tolerance protocol fixes the sensor")
    sensor_z = prescription.sensor_z
    if np.min(np.diff(vertices)) <= 0 or sensor_z <= vertices[-1]:
        raise InvalidOptics("tolerance perturbation reverses vertex order")
    faces = []
    for element in range(3):
        rotation = element_rotation(tilt[element])
        center = np.array([0.0, 0.0, np.mean(vertices[2*element:2*element+2])])
        for index in (2*element, 2*element+1):
            nominal = nominal_faces[index]
            surface = copy(nominal.surface)
            surface.profile = copy(surface.profile)
            curvature = nominal.curvature / (1 + radius_delta[index])
            surface.profile.cv = curvature
            surface.profile.update()
            vertex = center + rotation @ (np.array([0.0, 0.0, vertices[index]]) - center)
            vertex[:2] += decenter[element]
            faces.append(Face(surface, vertex, rotation, nominal.aperture, curvature,
                              nominal.glass_after, index_delta[element]))
    stop = prescription.faces[prescription.stop_index]
    faces.insert(prescription.stop_index, stop)
    if not faces[prescription.stop_index-1].vertex[2] < stop.vertex[2] < faces[prescription.stop_index+1].vertex[2]:
        raise InvalidOptics("the perturbed stop no longer lies within the air gap")
    clearance = sampled_perturbed_clearance(faces + [plane(sensor_z, faces[-1].aperture)])
    if clearance <= 0:
        raise InvalidOptics("surfaces or stop intersect in the perturbed system")
    return Prescription(faces, prescription.stop_index, sensor_z, clearance)


def sampled_perturbed_clearance(faces):
    """Minimum vertical gap where each adjacent pair has overlapping clear apertures."""
    vertical = np.array([0.0, 0.0, 1.0])
    clearance = math.inf
    for first, second in zip(faces[:-1], faces[1:]):
        lower = np.maximum(first.vertex[:2] - first.aperture, second.vertex[:2] - second.aperture)
        upper = np.minimum(first.vertex[:2] + first.aperture, second.vertex[:2] + second.aperture)
        if np.any(lower >= upper):
            raise InvalidOptics("adjacent clear apertures do not overlap")
        pair = math.inf
        directions = [face.frame.T @ vertical for face in (first, second)]
        for x in np.linspace(lower[0], upper[0], 19):
            for y in np.linspace(lower[1], upper[1], 19):
                intersections = []
                for face, direction in zip((first, second), directions):
                    point = face.frame.T @ (np.array([x, y, face.vertex[2]]) - face.vertex)
                    try:
                        distance, hit = face.surface.intersect(point, direction, eps=1e-10, z_dir=1)
                        on_face = surface_hit_is_resolved(face, hit)
                    except (TraceError, ValueError, FloatingPointError):
                        break
                    if not on_face or np.linalg.norm(hit[:2]) > face.aperture:
                        break
                    intersections.append(face.vertex[2] + distance)
                if len(intersections) == 2:
                    pair = min(pair, intersections[1] - intersections[0])
        if not math.isfinite(pair):
            raise InvalidOptics("no sampled overlap between perturbed neighboring surfaces")
        clearance = min(clearance, pair)
    return clearance


def surface_hit_is_resolved(face, point):
    # Some iterative RayOptics profiles can return a finite last iterate after
    # their iteration limit. Require the physical sag branch at the returned hit.
    sag = face.surface.profile.sag(*point[:2])
    return math.isfinite(sag) and abs(point[2] - sag) <= 1e-6


def paraxial(prescription, indices):
    """ABCD map of (height, index times angle), up to the physical stop and last surface."""
    matrix = np.eye(2)
    old_n, old_z = 1.0, 0.0
    stop_matrix = None
    for i, (face, n) in enumerate(zip(prescription.faces, indices)):
        z = face.vertex[2]
        matrix = np.array([[1.0, (z - old_z) / old_n], [0.0, 1.0]]) @ matrix
        matrix = np.array([[1.0, 0.0], [-(n - old_n) * face.curvature, 1.0]]) @ matrix
        if i == prescription.stop_index:
            stop_matrix = matrix.copy()
        old_n, old_z = n, z
    if matrix[1, 0] >= -1e-8 or abs(stop_matrix[0, 0]) < 1e-5:
        raise InvalidOptics("a positive focal length and a finite entrance pupil are required")
    focal_length = -1 / matrix[1, 0]
    pupil_z = stop_matrix[0, 1] / stop_matrix[0, 0]
    pupil_radius = prescription.faces[prescription.stop_index].aperture / abs(stop_matrix[0, 0])
    return focal_length, pupil_z, pupil_radius, -matrix[0, 0] / matrix[1, 0]


class Tracer:
    def __init__(self, prescription, spec, wavelength):
        self.wavelength = wavelength
        self.stop_index = prescription.stop_index + 1  # Account for the launch plane.
        self.sensor_z = prescription.sensor_z
        first = prescription.faces[0]
        low_sag = min(first.surface.profile.sag(r, 0.0) for r in np.linspace(0, first.aperture, 65))
        self.launch_z = min(-10.0, first.vertex[2] + low_sag - 3)
        self.faces = [plane(self.launch_z), *prescription.faces, plane(self.sensor_z)]
        self.indices = [1.0, *prescription.indices(spec, wavelength), 1.0]
        self.path = []
        for i, (face, n) in enumerate(zip(self.faces, self.indices)):
            transform = (IDENTITY, np.zeros(3))
            if i + 1 < len(self.faces):
                next_face = self.faces[i + 1]
                transform = (next_face.frame.T @ face.frame, face.frame.T @ (next_face.vertex - face.vertex))
            self.path.append((face.surface, None, transform, n, 1))

    def trace(self, launch, direction, *, stop_only=False):
        path = self.path[:self.stop_index + 1] if stop_only else self.path
        try:
            ray, opl, _ = trace_raw(iter(path), np.r_[launch, 0.0], direction,
                                    self.wavelength, intersect_obj=False)
            if not all(surface_hit_is_resolved(face, segment[0])
                       for face, segment in zip(self.faces[1:], ray[1:])):
                return None
        except (TraceError, ValueError, FloatingPointError):
            return None
        if not math.isfinite(opl) or any(segment[2] < -1e-9 for segment in ray[:-1]):
            return None
        if not all(np.isfinite(segment[0]).all() for segment in ray):
            return None
        return ray

    def aim(self, direction, entrance_z):
        guess = (self.launch_z - entrance_z) * direction[:2] / direction[2]

        def stop_error(launch):
            result = self.trace(launch, direction, stop_only=True)
            return result[-1][0][:2] if result is not None else np.array([1e3, 1e3])

        fit = root(stop_error, guess)
        if not np.isfinite(fit.x).all() or np.linalg.norm(stop_error(fit.x)) > 1e-6:
            raise InvalidOptics("the real chief ray cannot be aimed at the stop")
        return fit.x

    def ray_sample(self, launch, direction):
        ray = self.trace(launch, direction)
        if ray is None:
            return None
        passed = all(np.linalg.norm(segment[0][:2]) <= face.aperture + 1e-8
                     for face, segment in zip(self.faces[1:-1], ray[1:-1]))
        last_face = self.faces[-2]
        exit_point = last_face.vertex + last_face.frame @ ray[-2][0]
        launch_phase = direction @ np.r_[launch, self.launch_z]
        opl = launch_phase + sum(n * segment[2] for n, segment in zip(self.indices[:-2], ray[:-2]))
        return passed, exit_point, opl, ray[-1][0][:2]


class AngularPupil:
    """Interpolate real optical path and a sharp aperture in physical direction coordinates."""

    def __init__(self, launch, exit_points, optical_path, passed, reference, wavelength_mm, grid_size):
        directions = reference - exit_points
        distance = np.linalg.norm(directions, axis=1)
        if np.min(distance) < 1e-8:
            raise InvalidOptics("an exit point intersects the image reference")
        coordinates = directions[:, :2] / (distance[:, None] * wavelength_mm)
        coordinates -= coordinates[passed].mean(axis=0)
        phase = (optical_path + distance) / wavelength_mm
        self.phase = phase - phase[passed].mean()
        self.passed = passed.astype(float)
        self.opd_rms_waves = float(np.std(self.phase[passed]))
        try:
            self.mesh = Delaunay(coordinates)
        except QhullError as exc:
            raise InvalidOptics("the transmitted pupil has no two-dimensional angular support") from exc
        vertices = self.mesh.simplices
        entrance_edges = launch[vertices[:, 1:]] - launch[vertices[:, :1]]
        angular_edges = coordinates[vertices[:, 1:]] - coordinates[vertices[:, :1]]
        entrance_area = np.linalg.det(entrance_edges)
        angular_area = np.linalg.det(angular_edges)
        ratio = entrance_area / angular_area
        unique_x = np.unique(launch[:, 0])
        if len(unique_x) < 2:
            raise InvalidOptics("the transmitted launch coordinates have insufficient transverse support")
        grid_spacing = min(np.diff(unique_x))
        # Exclude triangles that connect nonadjacent launch cells across missing traces.
        local = np.max(np.ptp(launch[vertices], axis=1), axis=1) < 1.5 * grid_spacing
        core = local & np.all(passed[vertices], axis=1) & (np.abs(entrance_area) > 1e-9)
        if not np.any(core) or np.any(ratio[core] < 0) and np.any(ratio[core] > 0):
            raise InvalidOptics("angular pupil is folded or has insufficient connected support")
        self.amplitudes = np.where(local, np.sqrt(np.abs(ratio)), 0.0)
        lower, upper = coordinates[passed].min(axis=0), coordinates[passed].max(axis=0)
        # A one-ray spacing margin covers the interpolated pupil boundary.
        margin = 2 * (upper - lower) / math.sqrt(len(launch))
        xx, yy = np.meshgrid(*(np.linspace(lo - pad, hi + pad, grid_size)
                               for lo, hi, pad in zip(lower, upper, margin)), indexing="xy")
        self.grid = np.column_stack((xx.ravel(), yy.ravel()))
        self.zero = float(np.sum(abs(self.evaluate(self.grid)) ** 2))
        if self.zero <= 0:
            raise InvalidOptics("the angular pupil is empty")

    def evaluate(self, coordinates):
        ids = self.mesh.find_simplex(coordinates)
        result = np.zeros(len(coordinates), dtype=complex)
        valid = ids >= 0
        ids = ids[valid]
        transforms = self.mesh.transform[ids]
        offsets = coordinates[valid] - transforms[:, 2]
        weights = np.einsum("ijk,ik->ij", transforms[:, :2], offsets)
        weights = np.c_[weights, 1 - weights.sum(axis=1)]
        vertices = self.mesh.simplices[ids]
        aperture = np.sum(weights * self.passed[vertices], axis=1) >= .5
        phase = np.sum(weights * self.phase[vertices], axis=1)
        result[valid] = self.amplitudes[ids] * aperture * np.exp(2j * np.pi * phase)
        return result

    def otf(self, frequency, axis):
        shift = np.zeros(2)
        shift[axis] = frequency / 2
        plus = self.evaluate(self.grid + shift)
        minus = self.evaluate(self.grid - shift)
        return np.vdot(minus, plus) / self.zero


def chief_sample(tracer, field, paraxial_z):
    radians = math.radians(field)
    direction = np.array([0.0, math.sin(radians), math.cos(radians)])
    launch_center = tracer.aim(direction, paraxial_z)
    chief = tracer.ray_sample(launch_center, direction)
    if chief is None or not chief[0]:
        raise InvalidOptics(f"chief ray is obscured at {field:g} degrees and {tracer.wavelength:g} nm")
    return direction, launch_center, chief[-1]


def pupil_samples(tracer, field, paraxial_z, radius, grid_size):
    direction, launch_center, chief_xy = chief_sample(tracer, field, paraxial_z)
    coordinates = np.linspace(-1.10, 1.10, grid_size)
    recorded, launched, admitted = [], 0, 0
    for u in coordinates:
        for v in coordinates:
            inside = bool(u*u + v*v <= 1.0 + 1e-12)
            launched += inside
            point = launch_center + radius * np.array([u, v])
            sample = tracer.ray_sample(point, direction)
            if sample is None:
                continue
            passed, exit_point, opl, image = sample
            passed = bool(passed and inside)
            admitted += passed
            recorded.append((point, exit_point, opl, image, passed))
    if admitted < 9:
        raise InvalidOptics(f"too few rays at {field:g} degrees and {tracer.wavelength:g} nm")
    launch, exits, paths, images, passed = map(np.asarray, zip(*recorded))
    positions = images[passed]
    centroid = positions.mean(axis=0)
    return {
        "chief_xy_mm": chief_xy.tolist(),
        "centroid_xy_mm": centroid.tolist(),
        "rms_spot_mm": float(np.sqrt(np.mean(np.sum((positions - centroid)**2, axis=1)))),
        "geometric_throughput": admitted / launched,
        "launched_rays": launched, "transmitted_rays": admitted,
    }, (launch, exits, paths, passed)


def analyse(prescription, spec, pupil_grid, angular_grid):
    wavelengths = np.asarray(spec["design_wavelengths_nm"], dtype=float)
    weights = np.asarray(spec.get("spectral_weights", np.ones(len(wavelengths))), dtype=float)
    if weights.shape != wavelengths.shape or np.any(weights < 0) or not weights.sum() > 0:
        raise ValueError("spectral weights must be nonnegative with a nonzero sum")
    weights /= weights.sum()
    frequency = list(map(float, spec["mtf_frequencies_lp_mm"]))
    reference_wavelength = float(spec.get("reference_wavelength_nm", 587.5618))
    matches = np.flatnonzero(abs(wavelengths - reference_wavelength) < 1e-8)
    ref_index = int(matches[0]) if len(matches) else None
    traces = [Tracer(prescription, spec, wavelength) for wavelength in wavelengths]
    parameters = [paraxial(prescription, tracer.indices[1:-1]) for tracer in traces]
    if ref_index is None:
        reference_trace = Tracer(prescription, spec, reference_wavelength)
        efl, entrance_z, entrance_radius, bfl = paraxial(prescription, reference_trace.indices[1:-1])
    else:
        efl, entrance_z, entrance_radius, bfl = parameters[ref_index]
    geometry = {
        "sensor_z_mm": prescription.sensor_z, "efl_mm": efl, "f_number": efl / (2 * entrance_radius),
        "entrance_pupil_diameter_mm": 2 * entrance_radius, "entrance_pupil_z_mm": entrance_z,
        "paraxial_back_focal_length_mm": bfl, "min_axial_clearance_mm": prescription.clearance,
        "reference_wavelength_nm": reference_wavelength,
    }
    rows = []
    for field in spec["fields_deg"]:
        data = [pupil_samples(tracer, float(field), params[1], params[2], pupil_grid)
                for tracer, params in zip(traces, parameters)]
        if ref_index is None:
            _, _, chief_xy = chief_sample(reference_trace, float(field), entrance_z)
            reference_xy = chief_xy.tolist()
        else:
            reference_xy = data[ref_index][0]["chief_xy_mm"]
        reference = np.r_[reference_xy, prescription.sensor_z]
        result = {"field_deg": field, "common_sensor_reference_xy_mm": reference_xy, "monochromatic": []}
        otfs, transmissions = [], []
        for wavelength, (metrics, arrays) in zip(wavelengths, data):
            pupil = AngularPupil(*arrays, reference, wavelength * 1e-6, angular_grid)
            otf = np.array([[pupil.otf(f, axis) for f in frequency] for axis in range(2)])
            metrics.update(wavelength_nm=float(wavelength), opd_rms_waves=pupil.opd_rms_waves,
                           sagittal_mtf=abs(otf[0]).tolist(), tangential_mtf=abs(otf[1]).tolist())
            result["monochromatic"].append(metrics)
            transmissions.append(metrics["geometric_throughput"])
            otfs.append(otf)
        # Sum complex OTFs using spectral throughput. Only then take their modulus.
        poly = abs(np.average(np.asarray(otfs), axis=0, weights=weights * transmissions))
        ideal_y = efl * math.tan(math.radians(field))
        chiefs = np.array([entry["chief_xy_mm"] for entry in result["monochromatic"]])
        color = np.linalg.norm(chiefs[:, None, :] - chiefs[None, :, :], axis=2).max()
        result.update(polychromatic_sagittal_mtf=poly[0].tolist(),
                      polychromatic_tangential_mtf=poly[1].tolist(),
                      distortion_percent=100 * (reference_xy[1] - ideal_y) / ideal_y if ideal_y else 0.0,
                      transverse_color_mm=float(color))
        rows.append(result)
    min_mtf = {
        f"{f:g}": min(min(row[key][j] for key in ("polychromatic_sagittal_mtf", "polychromatic_tangential_mtf"))
                      for row in rows)
        for j, f in enumerate(frequency)
    }
    monochromatic = [entry for row in rows for entry in row["monochromatic"]]
    aggregate = {
        "min_polychromatic_mtf_by_frequency": min_mtf,
        "min_polychromatic_mtf": min(min_mtf.values()),
        "min_geometric_throughput": min(entry["geometric_throughput"] for entry in monochromatic),
        "max_rms_spot_mm": max(entry["rms_spot_mm"] for entry in monochromatic),
        "max_abs_distortion_percent": max(abs(row["distortion_percent"]) for row in rows),
        "max_transverse_color_mm": max(row["transverse_color_mm"] for row in rows),
    }
    return {
        "schema": SCHEMA, "valid": True, "solver": f"RayOptics {version('rayoptics')}",
        "pupil_grid": pupil_grid, "angular_quadrature_grid": angular_grid,
        "mtf_frequencies_lp_mm": frequency,
        "throughput_convention": "transmitted fraction of a uniformly illuminated paraxial entrance pupil; ideal AR and no absorption",
        "diffraction_convention": "scalar exit-pupil OPD and angular autocorrelation at a common fixed sensor point",
        "geometry": geometry, "aggregate": aggregate, "fields": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prescription", type=Path, required=True)
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--pupil-grid", type=int, default=31)
    parser.add_argument("--angular-grid", type=int, default=81)
    parser.add_argument("--fields", nargs="+", type=float)
    parser.add_argument("--perturbations", type=Path)
    parser.add_argument("--tolerance-pupil-grid", type=int, default=23)
    parser.add_argument("--tolerance-fields", nargs="+", type=float)
    args = parser.parse_args()
    if not 9 <= args.pupil_grid <= 81 or not 31 <= args.angular_grid <= 201:
        parser.error("pupil-grid must be 9–81 and angular-grid must be 31–201")
    if not 9 <= args.tolerance_pupil_grid <= 81:
        parser.error("tolerance-pupil-grid must be 9–81")
    spec = json.loads(args.spec.read_bytes())
    if args.fields is not None:
        spec["fields_deg"] = args.fields
    try:
        try:
            raw = json.loads(args.prescription.read_bytes())
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise InvalidPrescription("prescription is not valid JSON") from exc
        prescription = read_prescription(raw, spec)
        result = analyse(prescription, spec, args.pupil_grid, args.angular_grid)
        if args.perturbations:
            changes = json.loads(args.perturbations.read_bytes())
            if not isinstance(changes, list) or not 1 <= len(changes) <= 64:
                raise ValueError("perturbations must contain one to sixty-four trusted cases")
            tolerance_spec = dict(spec)
            if args.tolerance_fields:
                tolerance_spec["fields_deg"] = args.tolerance_fields
            result["tolerances"] = []
            for i, change in enumerate(changes):
                name = change.get("name", f"case_{i+1}")
                try:
                    trial = analyse(perturbed(prescription, change), tolerance_spec,
                                    args.tolerance_pupil_grid, args.angular_grid)
                    record = {"name": name, "valid": True, "geometry": trial["geometry"],
                              "aggregate": trial["aggregate"]}
                except InvalidOptics as exc:
                    record = {"name": name, "valid": False, "reason": str(exc)}
                result["tolerances"].append(record)
            admitted = [record["aggregate"] for record in result["tolerances"] if record["valid"]]
            all_valid = len(admitted) == len(changes)
            min_mtf = {
                key: min(row["min_polychromatic_mtf_by_frequency"][key] for row in admitted)
                if all_valid else 0.0
                for key in result["aggregate"]["min_polychromatic_mtf_by_frequency"]
            }
            result["tolerance_aggregate"] = {
                "case_count": len(changes), "valid_case_count": len(admitted),
                "min_geometric_throughput": min(row["min_geometric_throughput"] for row in admitted)
                if all_valid else 0.0,
                "min_polychromatic_mtf_by_frequency": min_mtf,
                "min_polychromatic_mtf": min(min_mtf.values()),
            }
    except (InvalidPrescription, InvalidOptics) as exc:
        kind = "invalid_prescription" if isinstance(exc, InvalidPrescription) else "optically_invalid"
        result = {"schema": SCHEMA, "valid": False, "kind": kind, "reason": str(exc)}
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
