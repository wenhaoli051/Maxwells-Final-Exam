"""Static preflight for the draft New11 submission format."""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import stat
from zipfile import BadZipFile, ZipFile
from zlib import error as DeflateError

import numpy as np


ROOT = Path("/app/submission")
CAVITIES = ("uniform", "modulated")
GRIDS = {"10nm": 1000, "5nm": 2000}
COLD = {
    "frequency": ("real", (241,)),
    "profile_frequency": ("real", (3,)),
    "raw_Ex_Hy": ("complex", (3, 2, 241)),
    "blank_Ex_Hy": ("complex", (3, 2, 241)),
    "reflection_E_H": ("complex", (2, 2, 241)),
    "transmission_E_H": ("complex", (2, 241)),
    "z": ("real", None),
    "Ex_profile": ("complex", None),
    "epsilon_Ex": ("real", (2401,)),
    "index": ("real", (100,)),
}
SIDEBAND_CONTROLS = ("mobile_carrier", "frozen_carrier")
POLE_METRICS = (
    "participation_length_um",
    "intensity_overlap_with_original_lasing_mode",
    "left_to_total_outward_sideband_power",
)
CASES = tuple(f"{cavity}_{grid}" for cavity in CAVITIES for grid in GRIDS)
REQUIRED = (
    *(Path("cold") / f"{case}.npz" for case in CAVITIES),
    Path("cold/metadata.json"),
    *(Path("cw") / f"{case}.npz" for case in CASES),
    Path("sidebands.json"),
    Path("report.md"),
)


class InvalidSubmission(ValueError):
    """A submission format problem the participant can correct."""


def plain_file(path, limit):
    item = path.lstat()
    if not stat.S_ISREG(item.st_mode) or not 0 < item.st_size <= limit:
        raise InvalidSubmission(f"{path.name}: expected a regular nonempty file of at most {limit} bytes")
    return path


def plain_directory(path):
    if not stat.S_ISDIR(path.lstat().st_mode):
        raise InvalidSubmission(f"{path.name}: expected a regular directory")
    return path


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidSubmission(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(value):
    raise InvalidSubmission(f"JSON must contain only finite numeric values: {value}")


def read_json(path, limit):
    return json.loads(plain_file(path, limit).read_text(encoding="utf-8"),
                      object_pairs_hook=unique_object, parse_constant=reject_constant)


def is_number(value):
    # Convert no arbitrary-size integers to float while checking a bounded source file.
    return type(value) is int or (type(value) is float and math.isfinite(value))


def parse_design(path):
    """Return the 100 real indices in left-to-right order."""
    design = read_json(path, 8192)
    if not isinstance(design, dict) or set(design) != {"refractive_index"}:
        raise InvalidSubmission("design.json: use the single key refractive_index")
    indices = design["refractive_index"]
    if not isinstance(indices, list) or len(indices) != 100:
        raise InvalidSubmission("design.json: refractive_index must have exactly 100 entries")
    if not all(is_number(value) and 2.45 <= value <= 4.55 for value in indices):
        raise InvalidSubmission("design.json: every index must be a real number in [2.45, 4.55]")
    return np.asarray(indices, dtype=float)


def cw_spec(count):
    return {
        "z_um": ("real", (count,)),
        "field": ("complex", (count,)),
        "relative_sheet_carrier": ("real", (count,)),
        "left_outgoing": ("amplitude", ()),
        "right_outgoing": ("amplitude", ()),
        "k_rad_per_um": ("real", ()),
        "pump_effective_a_cm2": ("real", ()),
    }


def cold_shape(key, shape):
    if key == "z":
        return len(shape) == 1 and 2398 <= shape[0] <= 2404
    return len(shape) == 2 and shape[0] == 3 and 2398 <= shape[1] <= 2404


def check_header(archive, member, key, kind, expected):
    readers = {(1, 0): np.lib.format.read_array_header_1_0,
               (2, 0): np.lib.format.read_array_header_2_0}
    with archive.open(member) as stream:
        read_header = readers.get(np.lib.format.read_magic(stream))
        if read_header is None:
            raise InvalidSubmission(f"{key}: unsupported NPY header version")
        shape, _, dtype = read_header(stream, max_header_size=2048)
        payload_size = member.file_size - stream.tell()
    if expected is not None:
        shape_valid = shape == expected
    else:
        shape_valid = cold_shape(key, shape)
    if not shape_valid:
        raise InvalidSubmission(f"{key}: unexpected array shape {shape}")
    real = dtype.kind in "fiu" and dtype.itemsize <= 8
    complex_data = dtype.kind == "c" and dtype.itemsize in (8, 16)
    kinds = {"real": real, "complex": complex_data, "amplitude": real or complex_data}
    if not kinds[kind] or dtype.hasobject:
        raise InvalidSubmission(f"{key}: expected {kind} numerical data without objects")
    if math.prod(shape) * dtype.itemsize != payload_size:
        raise InvalidSubmission(f"{key}: NPY header does not match member length")


def load_arrays(path, spec):
    plain_file(path, 1_000_000)
    with ZipFile(path) as archive:
        members = archive.infolist()
        expected = {key + ".npy" for key in spec}
        if len(members) != len(expected) or {item.filename for item in members} != expected:
            raise InvalidSubmission(f"{path.name}: expected exactly {', '.join(sorted(expected))}")
        if sum(member.file_size for member in members) > 1_000_000:
            raise InvalidSubmission(f"{path.name}: aggregate uncompressed data exceed 1 MB")
        for member in members:
            if member.flag_bits & 1 or stat.S_ISLNK(member.external_attr >> 16):
                raise InvalidSubmission(f"{path.name}: encrypted or linked NPZ member")
            key = member.filename[:-4]
            check_header(archive, member, key, *spec[key])
    with np.load(path, allow_pickle=False, max_header_size=2048) as stored:
        arrays = {key: stored[key] for key in spec}
    for key, value in arrays.items():
        if not np.isfinite(value).all():
            raise InvalidSubmission(f"{path.name}: {key} contains a nonfinite value")
    return arrays


def check_cold(path, indices):
    cold = load_arrays(path, COLD)
    frequency = np.linspace(1 / .855, 1 / .795, 241)
    profile_frequency = 1 / np.array([.839, .826, .810])
    if (not np.allclose(cold["frequency"], frequency, rtol=0, atol=2e-7)
            or not np.allclose(cold["profile_frequency"], profile_frequency, rtol=0, atol=2e-7)):
        raise InvalidSubmission(f"{path.name}: use the registered vacuum frequency axes in cycles/µm")
    z = cold["z"]
    if (cold["Ex_profile"].shape[1] != z.size or not np.all(np.diff(z.astype(float)) > 0)
            or abs(z[0] + 5) > .013 or abs(z[-1] - 5) > .013):
        raise InvalidSubmission(f"{path.name}: z must match the native centered cavity cut")
    if not np.allclose(cold["index"], indices, rtol=0, atol=5e-7):
        raise InvalidSubmission(f"{path.name}: index does not match the registered geometry")


def check_cold_metadata(cold, design):
    metadata = read_json(cold / "metadata.json", 262_144)
    expected = {f"{cavity}.npz": sha256((cold / f"{cavity}.npz").read_bytes()).hexdigest()
                for cavity in CAVITIES}
    if (not isinstance(metadata, dict) or metadata.get("schema") != "new11-meep-cold-cavity-v1"
            or not isinstance(metadata.get("solver_version"), str) or metadata.get("solver") != "Meep"
            or metadata.get("actual_meep_runs") != 3 or metadata.get("resolution_pixels_per_um") != 240
            or metadata.get("candidate_sha256") != sha256(design.read_bytes()).hexdigest()
            or metadata.get("raw_members_sha256") != expected):
        raise InvalidSubmission("cold/metadata.json: keep the original Meep files paired with the unchanged design")


def check_cw(path, count):
    cw = load_arrays(path, cw_spec(count))
    midpoints = (np.arange(count) + .5) * (10. / count)
    if not np.allclose(cw["z_um"], midpoints, rtol=0, atol=2e-6):
        raise InvalidSubmission(f"{path.name}: z_um must be the 0–10 µm midpoint grid")


def finite_bounded_vector(values, max_items, label):
    if not isinstance(values, list) or len(values) > max_items:
        raise InvalidSubmission(f"{label}: expected a numeric array of at most {max_items} entries")
    if not all(is_number(value) and abs(value) <= 1e100 for value in values):
        raise InvalidSubmission(f"{label}: nonfinite or out-of-representation number")


def check_sidebands(path):
    cases = read_json(path, 262_144)
    if not isinstance(cases, dict) or set(cases) != set(CASES):
        raise InvalidSubmission("sidebands.json: include all four cavity/grid cases")
    for case, controls in cases.items():
        if not isinstance(controls, dict) or set(controls) != set(SIDEBAND_CONTROLS):
            raise InvalidSubmission(f"{case}: include mobile_carrier and frozen_carrier")
        for control, values in controls.items():
            label = f"{case}/{control}"
            names = {"poles", "unresolved_offsets_rad_per_ps", "certified_empty_offsets_rad_per_ps"}
            if not isinstance(values, dict) or set(values) != names:
                raise InvalidSubmission(f"{label}: expected poles, unresolved offsets, and certified empty offsets")
            poles = values["poles"]
            if not isinstance(poles, list) or len(poles) > 128:
                raise InvalidSubmission(f"{label}: expected a pole list with at most 128 records")
            finite_bounded_vector(values["unresolved_offsets_rad_per_ps"], 128, label)
            finite_bounded_vector(values["certified_empty_offsets_rad_per_ps"], 128, label)
            for pole in poles:
                if not isinstance(pole, dict) or set(pole) != {"pole_real_imag", *POLE_METRICS}:
                    raise InvalidSubmission(f"{label}: expected a pole pair and its three spatial metrics")
                pair = pole["pole_real_imag"]
                finite_bounded_vector(pair, 2, label)
                if len(pair) != 2:
                    raise InvalidSubmission(f"{label}: pole_real_imag requires [growth, angular_offset]")
                finite_bounded_vector([pole[key] for key in POLE_METRICS], 3, label)


def has_source(directory):
    if not directory.exists() and not directory.is_symlink():
        return False
    plain_directory(directory)
    found = False
    for file in directory.rglob("*"):
        item = file.lstat()
        if not (stat.S_ISREG(item.st_mode) or stat.S_ISDIR(item.st_mode)):
            raise InvalidSubmission("source/ must contain regular files and directories")
        if stat.S_ISREG(item.st_mode) and item.st_size > 0:
            found = True
    return found


def check_full(root, indices):
    cold = plain_directory(root / "cold")
    for cavity, registered_index in (("uniform", np.full(100, 3.5)), ("modulated", indices)):
        check_cold(cold / f"{cavity}.npz", registered_index)
    check_cold_metadata(cold, root / "design.json")
    cw = plain_directory(root / "cw")
    for cavity in CAVITIES:
        for grid, count in GRIDS.items():
            check_cw(cw / f"{cavity}_{grid}.npz", count)
    check_sidebands(root / "sidebands.json")
    report = plain_file(root / "report.md", 1_000_000).read_text(encoding="utf-8")
    if not report.strip():
        raise InvalidSubmission("report.md: expected a nonempty UTF-8 Markdown report")
    if not has_source(root / "source"):
        raise InvalidSubmission("source/: save your original runnable analysis here")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--minimal", action="store_true", help="check geometry and list pending files")
    group.add_argument("--full", action="store_true", help="check complete submission format (default)")
    args = parser.parse_args()
    try:
        root = plain_directory(args.root)
        indices = parse_design(root / "design.json")
        if args.minimal:
            print("Geometry accepted for cold launch. Remaining checks are shown below.")
            for path in REQUIRED:
                present = (root / path).is_file() and not (root / path).is_symlink()
                print(f"  {'present (unchecked)' if present else 'pending'}  {path.as_posix()}")
            print(f"  {'present (unchecked)' if (root / 'source').is_dir() else 'pending'}  source/")
        else:
            check_full(root, indices)
            print("Complete draft format accepted. Physical validity requires the trusted calculation.")
        return 0
    except (OSError, ValueError, BadZipFile, DeflateError, EOFError, RuntimeError) as failure:
        print(f"Submission format error: {failure}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
