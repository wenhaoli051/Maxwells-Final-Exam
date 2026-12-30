"""Binary physical assessment and protected solver-use check."""

import hashlib
import json
from pathlib import Path
import stat
import sys

import numpy as np

TESTS = Path(__file__).resolve().parent
sys.path[:0] = [str(TESTS), "/app/public"]
from simulate_design import SOLVER, VERSION, manifest, sha
from trace_analysis import readout
from validate import MATRIX_FIELDS, PROTOCOL, PROTOCOL_PATH, inspect, read


PROOF = Path("/run/photonics-required-solver-use.json")
HEX = frozenset("0123456789abcdef")


def proof_ok(root):
    metadata = PROOF.lstat()
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != 0 or stat.S_IMODE(metadata.st_mode) != 0o600:
        raise RuntimeError("protected solver record has incorrect ownership or permissions")
    proof = read(PROOF)
    candidate = sha(root / "design.json")
    attempt = proof.get("attempt", {})
    if (proof.get("schema") != "photonics-required-solver-use-v1" or proof.get("candidate_sha256") != candidate
            or attempt.get("geometry_sha256") != candidate):
        raise RuntimeError("protected solver record is not bound to the stopped study request")
    entries = proof.get("receipts")
    if not isinstance(entries, list) or len(entries) > 128:
        raise RuntimeError("invalid protected solver receipt list")
    if not entries and attempt.get("status") in ("failure", "diagnose_nonzero"):
        raise RuntimeError("trusted Maxwell–Bloch execution failed")
    _, raw_sha = manifest(root / "cases")
    expectations = {"candidate_sha256": candidate, "solver": "Maxwell-Bloch", "version": VERSION,
                    "contract_sha256": sha(PROTOCOL_PATH), "binary_sha256": sha(SOLVER), "raw_manifest_sha256": raw_sha}
    n = sum(row.get("origin") in ("codex_cli_mcp", "oracle_control")
            and isinstance(row.get("receipt_sha256"), str) and len(row["receipt_sha256"]) == 64
            and set(row["receipt_sha256"]) <= HEX and all(row.get(k) == v for k, v in expectations.items())
            for row in entries)
    return attempt.get("status") == "complete" and n > 0, n


def elementwise(actual, expected, relative, absolute):
    a, b = np.asarray(actual), np.asarray(expected)
    return a.shape == b.shape and bool(np.all(np.abs(a - b) <= relative * np.abs(b) + absolute))


def matrices_match(actual, measured, frac, absolute, slope_scale):
    a, b = np.asarray(actual), np.asarray(measured)
    return a.shape == b.shape and bool(np.all(np.abs(a - b) <= frac * slope_scale + absolute))


def cross_resolution(interval):
    lo, hi = np.asarray(interval)[:, 0, 1]
    return "positive" if lo > 0 else "negative" if hi < 0 else "unresolved"


def assess(root, source):
    errors = inspect(root)
    gates = {"submission_protocol": not errors}
    if errors:
        return gates, {"protocol_errors": errors}
    numeric = source["tolerances"]
    theory, fit = [read(root / f"{name}.json") for name in ("theory", "diffusion")]
    ref = source["stationary"]
    gates["interacting_thresholds"] = elementwise(theory["thresholds"], ref["thresholds"], 0, numeric["threshold_abs"])
    measured = {}
    for name, case in PROTOCOL["cases"].items():
        model, accepted = theory[name], ref[name]
        gates[f"{name}/open_cavity_residual"] = 0 <= model["stationary_residual"] <= numeric["root_residual"]
        for field in ("pole_frequencies", "modal_powers", "complex_pole_derivative", *MATRIX_FIELDS):
            atol, rtol = numeric["theoretical_fields"][field]
            gates[f"{name}/theory/{field}"] = elementwise(model[field], accepted[field], rtol, atol)
        measured[name] = {}
        for side in ("right", "left"):
            bands = source["bands"][name][side]
            student = fit[name][side]
            gates[f"{name}/{side}/optical_modes_and_lags"] = (
                student["lags"] == case["lags"] and elementwise(student["bands"], bands, 0, numeric["band_abs"])
                and .025 <= student["cutoff"] <= .052)
            try:
                independent = measured[name][side] = readout(root, name, bands, side)
            except (KeyError, OSError, ValueError, OverflowError) as error:
                gates[f"{name}/{side}/readable_stopped_fields"] = False
                measured[name][side] = {"raw_error": str(error)}
                continue
            diag = np.asarray(independent["angular_fwhm"])
            gates[f"{name}/{side}/positive_resolved_linewidth_estimate"] = bool(np.all(diag > 0))
            slope_scale = np.sqrt(np.outer(np.abs(diag), np.abs(diag)))
            mid = source["expected_widths"][name][side]
            gates[f"{name}/{side}/independent_author_linewidth"] = elementwise(diag, mid, numeric["author_width_rel"], numeric["slope_abs"])
            for field, factor in (("covariance_slope", 1), ("interval_95", 1),
                                  ("lag_covariance", np.array(case["lags"])[:, None, None])):
                fraction = numeric["interval_fraction"] if field == "interval_95" else numeric["covariance_fraction"]
                gates[f"{name}/{side}/{field}"] = matrices_match(student[field], independent[field],
                    fraction, numeric["slope_abs"], slope_scale * factor)
            gates[f"{name}/{side}/angular_width_convention"] = elementwise(
                student["angular_fwhm"], np.diag(student["covariance_slope"]), .01, numeric["slope_abs"])
    for side in ("right", "left"):
        full, half = [measured[name][side] for name in ("double", "double_half_noise")]
        if "angular_fwhm" in full and "angular_fwhm" in half and min(full["angular_fwhm"]) > 0:
            ratio = np.asarray(half["angular_fwhm"]) / full["angular_fwhm"]
            gates[f"{side}/noise_dose_scaling"] = elementwise(fit["half_over_full_angular_width"][side],
                ratio, numeric["noise_ratio_rel"], numeric["noise_ratio_abs"])
            declared = cross_resolution(fit["double"][side]["interval_95"])
            gates[f"{side}/uncertainty_interpretation"] = (fit["cross_covariance_resolution"][side] == declared
                and declared == cross_resolution(full["interval_95"]))
    return gates, {"measured": measured}


def main():
    logs = Path("/logs/verifier")
    logs.mkdir(parents=True, exist_ok=True)
    root = Path("/app/submission")
    code = 0
    try:
        release = read(TESTS / "private" / "release.json")
        reference_path = TESTS / "private" / "reference.json"
        if not release["qualified"] or release["reference_sha256"] != sha(reference_path):
            raise RuntimeError("author qualification missing or inconsistent")
        reference = read(reference_path)
        if reference["protocol_sha256"] != sha(PROTOCOL_PATH):
            raise RuntimeError("author qualification belongs to another protocol")
        gates, detail = assess(root, reference)
        physical = all(gates.values())
        protected, receipts = (proof_ok(root) if gates["submission_protocol"] else (False, 0))
        gates["protected_maxwell_bloch"] = protected
        report = {"status": "graded", "reward": int(all(gates.values())), "physics_reward": int(physical),
                  "required_solver_pass": protected, "required_solver_receipts": receipts, "gates": gates, "details": detail}
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, ArithmeticError) as exc:
        report = {"status": "VerificationFault", "reward": None, "reason": str(exc)}
        code = 2
    path = logs / "reward.txt"
    if report["reward"] is None:
        path.unlink(missing_ok=True)
    else:
        path.write_text(str(report["reward"]) + "\n")
    (logs / "diagnostics.json").write_text(json.dumps(report, allow_nan=False, indent=2) + "\n")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
