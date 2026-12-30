"""Trusted Q11 binary evaluation with mandatory full-wave Meep solves."""

import argparse
import errno
import json
import os
from pathlib import Path
import stat
import sys
import tempfile

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS))

import meep as mp
import numpy as np

from meep_reflection import measure

SCHEMA = "q11_metagrating_submission_v1"
COARSE, FINE = 45, 65
HOLDOUT = ((.989, 5.8, -.0027), (1.011, 8.25, .0025), (.993, 8.4, .0029),
           (1.007, 5.65, -.0023))


class InvalidSubmission(ValueError):
    pass


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidSubmission("duplicate JSON key")
        result[key] = value
    return result


def read_design(path, spec):
    try:
        if not stat.S_ISDIR(path.parent.lstat().st_mode):
            raise InvalidSubmission("submission directory must be an ordinary directory")
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise InvalidSubmission("design.json must be an ordinary file")
            payload = stream.read(32_769)
    except (FileNotFoundError, PermissionError, IsADirectoryError) as exc:
        raise InvalidSubmission("missing or unreadable design.json") from exc
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.EINVAL):
            raise InvalidSubmission("design.json must be an ordinary file") from exc
        raise
    if len(payload) > 32_768:
        raise InvalidSubmission("design.json exceeds 32768 bytes")
    try:
        design = json.loads(payload.decode("utf-8"), object_pairs_hook=unique_keys)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise InvalidSubmission(f"invalid JSON: {exc}") from exc
    if (not isinstance(design, dict) or set(design) != {"schema", "ridges"}
            or design["schema"] != SCHEMA):
        raise InvalidSubmission("invalid submission schema")
    rows = design["ridges"]
    if not isinstance(rows, list) or len(rows) != 4:
        raise InvalidSubmission("submit four ridges in increasing center order")
    specs = spec["ridges"]
    for row, anchor in zip(rows, specs["center_nominals"], strict=True):
        if not isinstance(row, dict) or set(row) != {"center", "width"}:
            raise InvalidSubmission("a ridge has exactly center and width")
        c, w = row["center"], row["width"]
        if type(c) not in (float, int) or not abs(c - anchor) <= specs["center_max_delta"] + 1e-10:
            raise InvalidSubmission("ridge center outside the corresponding anchor range")
        lo, hi = specs["width_bounds"]
        if type(w) not in (float, int) or not lo - 1e-10 <= w <= hi + 1e-10:
            raise InvalidSubmission("ridge width outside allowed range")
    centers = np.array([row["center"] for row in rows])
    widths = np.array([row["width"] for row in rows])
    gap = np.diff(np.r_[centers, centers[0] + spec["period"]]) - (widths + np.roll(widths, -1)) / 2
    if np.min(gap) < specs["minimum_air_gap"] - 1e-10:
        raise InvalidSubmission("adjacent ridge air gap too small, including the periodic seam")
    return design


def circular_difference(angle, target):
    return abs((angle - target + 180) % 360 - 180)


def quality(row):
    if row["orders"] != [-1, 0, 1]:
        raise RuntimeError("verification condition does not have exactly three propagating channels")
    if not np.isfinite([*row["power"], row["phase_deg"], row["independent_flux"],
                        row["max_two_plane_mismatch"]]).all():
        raise RuntimeError("non-finite Meep readout")
    power = sum(row["power"])
    flux = row["independent_flux"]
    return {"power_closure": abs(power - 1) <= .045,
            "independent_flux": abs(flux - 1) <= .045 and abs(flux - power) <= .03,
            "phase_plane_check": row["max_two_plane_mismatch"] <= .035}


def performance(spec, row, nominal):
    powers, phase = spec["targets"]["powers"], spec["targets"]["phase_deg"]
    allowed = (.085, .09, 16) if nominal else (.12, .13, 24)
    errors = np.abs(np.array(row["power"])[[0, 2]] - powers)
    return {"target_powers": bool(max(errors) <= allowed[0]),
            "specular_suppression": row["power"][1] <= allowed[1],
            "relative_phase": circular_difference(row["phase_deg"], phase) <= allowed[2]}


def evaluate(spec, design):
    f0, theta0 = spec["nominal"]["frequency"], spec["nominal"]["angle_deg"]
    fine = measure(spec, design, f0, theta0, 0, FINE)
    coarse = measure(spec, design, f0, theta0, 0, COARSE)
    nominal_gates = {**quality(fine), **performance(spec, fine, True)}
    coarse_gates = quality(coarse)
    resolution_gates = {
        "mesh_power_change": bool(np.max(np.abs(np.array(fine["power"]) - coarse["power"])) <= .045),
        "mesh_relative_phase_change": circular_difference(fine["phase_deg"], coarse["phase_deg"]) <= 8,
    }
    result = {"nominal_fine": {**fine, "gates": nominal_gates},
              "nominal_coarse": {**coarse, "gates": coarse_gates}, "resolution_gates": resolution_gates,
              "holdouts": []}
    passed = all(nominal_gates.values()) and all(coarse_gates.values()) and all(resolution_gates.values())
    if not passed:
        return False, result
    for frequency, angle, bias in HOLDOUT:
        row = measure(spec, design, frequency, angle, bias, FINE)
        gates = {**quality(row), **performance(spec, row, False)}
        result["holdouts"].append({**row, "gates": gates})
        passed = passed and all(gates.values())
    return passed, result


def publish(path, content):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(content)
    try:
        temporary.chmod(0o644)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--spec", type=Path, default=TESTS / "spec.json")
    parser.add_argument("--submission", type=Path, default=Path("/app/submission/design.json"))
    parser.add_argument("--log-dir", type=Path, default=Path("/logs/verifier"))
    args = parser.parse_args()
    args.log_dir.mkdir(parents=True, exist_ok=True)
    reward = args.log_dir / "reward.txt"
    reward.unlink(missing_ok=True)
    mp.verbosity(0)
    try:
        spec = json.loads(args.spec.read_bytes())
        design = read_design(args.submission, spec)
        passed, details = evaluate(spec, design)
        details["status"] = "pass" if passed else "fail"
    except InvalidSubmission as exc:
        passed, details = False, {"status": "invalid_submission", "reason": str(exc)}
    except Exception as exc:
        publish(args.log_dir / "details.json", json.dumps({"status": "verifier_error", "reason": str(exc)}) + "\n")
        raise
    publish(args.log_dir / "details.json", json.dumps(details, indent=2, allow_nan=False) + "\n")
    publish(reward, f"{int(passed)}\n")


if __name__ == "__main__":
    main()
