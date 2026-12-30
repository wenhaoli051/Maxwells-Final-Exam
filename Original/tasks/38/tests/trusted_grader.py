"""Validate Q10 results against receipt-bound monodromy, edge and time-domain audits."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import linear_sum_assignment


ROOT = Path(__file__).resolve().parent
OMEGAS = (1.6, 1.8, 1.9)
KINDS = ("strength", "resonance")
PROBE = (.85, 1.8, .01, .37)
STATE = np.array([1, .3 + .1j, .2 - .1j, .1 + .4j])


class Invalid(Exception):
    pass


def read(path):
    return json.loads(path.read_bytes())


def samples(entries, fields):
    if not isinstance(entries, list) or len(entries) > 100:
        raise Invalid("expected a bounded sample list")
    result = {}
    for entry in entries:
        if not isinstance(entry, dict) or any(field not in entry for field in fields):
            raise Invalid("sample keys missing")
        key = tuple(entry[field] for field in fields)
        if any(isinstance(item, bool) or not isinstance(item, (str, float, int)) for item in key) or key in result:
            raise Invalid("invalid or duplicate sample key")
        result[key] = entry
    return result


def arr(value, shape):
    try:
        result = np.asarray(value)
        if result.dtype.kind not in "iuf":
            raise Invalid("array entries must be real numbers")
        result = result.astype(float, copy=False)
    except (TypeError, ValueError, OverflowError) as exc:
        raise Invalid("non-numeric array") from exc
    if result.shape != shape or not np.isfinite(result).all():
        raise Invalid("invalid array shape or nonfinite value")
    return result


def complex_pairs(value, shape):
    a = arr(value, (*shape, 2))
    return a[..., 0] + 1j * a[..., 1]


def unpack_rows(document, key, fields, reference_rows):
    if not isinstance(document, dict) or key not in document:
        raise Invalid(f"{key} missing")
    got = samples(document[key], fields)
    want = samples(reference_rows, fields)
    if got.keys() != want.keys():
        raise Invalid(f"{key} must cover every prescribed case exactly once")
    return [(got[key], want[key]) for key in want]


def multiplier_error(a, b):
    cost = abs(complex_pairs(a, (4,))[:, None] - complex_pairs(b, (4,))[None, :])
    row, col = linear_sum_assignment(cost)
    return float(np.max(cost[row, col]))


def work_probe(kind):
    k, omega, gamma, t = PROBE
    m, wp2 = .1, 2.25
    modulation = m * np.cos(omega * t)
    rate = -m * omega * np.sin(omega * t)
    f, fd, r, rd = (1 + modulation, rate, 1, 0) if kind == "strength" else (1, 0, 1 + modulation, rate)
    a = np.array([[0, -1j * k, -fd, -f], [-1j * k, 0, 0, 0],
                  [0, 0, 0, 1], [wp2, 0, -r, -gamma]], complex)
    e, b, q, v = STATE
    h = (abs(e)**2 + abs(b)**2) / 2 + f * (abs(v)**2 + r * abs(q)**2) / (2 * wp2)
    pump = -fd * (np.conj(e) * q).real + fd * (abs(v)**2 + r * abs(q)**2) / (2 * wp2) + f * rd * abs(q)**2 / (2 * wp2)
    damping = f * gamma * abs(v)**2 / wp2
    return a, np.array([h, pump, damping])


def check(d, evidence, source, edge_reference, time_reference, cal):
    if set(d) != {"schema_version", "question", "evidence", "design"} or d["schema_version"] != "q10-v2" or d["question"] != "q10":
        raise Invalid("submission schema version, question or top-level keys differ")
    if set(evidence) != {"band_edges", "floquet", "time_history", "derivation_checks"}:
        raise Invalid("missing prescribed evidence declarations")
    result = {}
    threshold_gains = samples([row for row in source["records"] if row["gamma"] == .01], ("kind", "omega"))
    rows = unpack_rows(evidence["band_edges"], "cases", ("kind", "omega", "m"), edge_reference["checks"])
    exact_errors, weak_errors, loss_errors, usable_errors = [], [], [], []
    for actual, expected in rows:
        exact_errors.append(np.max(abs(arr(actual.get("lossless_edges"), (2,)) - [expected["left"], expected["right"]])))
        weak_errors.append(np.max(abs(arr(actual.get("weak_edges"), (2,)) - expected["weak_edges"])))
        if expected["m"] == .1:
            damped = expected["gamma_0p01_positive_growth_intervals"]
            usable = threshold_gains[(expected["kind"], expected["omega"])]["segments_g_above_1e-5"]
            for field, refs, errors in (("damped_positive_edges", damped, loss_errors), ("damped_usable_edges", usable, usable_errors)):
                if refs:
                    if len(refs) != 1:
                        raise RuntimeError("unrecognized reference interval count")
                    errors.append(np.max(abs(arr(actual.get(field), (2,)) - [refs[0]["left"], refs[0]["right"]])))
                elif actual.get(field) != []:
                    raise Invalid("expected the declared loss case to contain no gain interval")
    result.update(lossless_edge_error=float(max(exact_errors)), weak_edge_error=float(max(weak_errors)),
                  damped_positive_edge_error=float(max(loss_errors)), damped_usable_edge_error=float(max(usable_errors)))
    expected_best = max((row for row in edge_reference["checks"] if row["m"] == .1), key=lambda row: row["width"])
    design = d["design"]
    if not isinstance(design, dict) or set(design) != {"kind", "omega"}:
        raise Invalid("design must select a mechanism and modulation frequency")
    result["max_width_design"] = bool((design["kind"], design["omega"]) == (expected_best["kind"], expected_best["omega"]))

    spectra = unpack_rows(evidence["floquet"], "modulated", ("kind", "omega", "gamma", "k"), source["validation_samples"])
    for method in ("monodromy", "harmonic_7", "harmonic_11"):
        result[method + "_error"] = max(multiplier_error(a.get(method), b["multipliers"]) for a, b in spectra)
    static = unpack_rows(evidence["floquet"], "static", ("k",), source["static_samples"])
    result["static_polariton_error"] = max(multiplier_error(a.get("multipliers"), b["multipliers"]) for a, b in static)

    time_rows = unpack_rows(evidence["time_history"], "checks", ("kind", "k"), time_reference["checks"])
    time_errors, balance = [], []
    for actual, expected in time_rows:
        fine = arr(actual.get("fine_history"), (12, 3))
        coarse = arr(actual.get("coarse_history"), (12, 3))
        exact = np.asarray(expected["history"])
        if np.any(fine[:, 1:] <= 0) or np.any(coarse[:, 1:] <= 0):
            raise Invalid("time history must contain positive norm and energy")
        time_errors.append(float(np.linalg.norm(fine - exact) / np.linalg.norm(exact[:, 1:])))
        time_errors.append(float(np.linalg.norm(coarse - fine) / np.linalg.norm(fine[:, 1:])))
        accumulated = arr(actual.get("net_work"), (12,))
        e, b, q, v = STATE
        f, r = (1.1, 1.) if actual["kind"] == "strength" else (1., 1.1)
        initial = (abs(e)**2 + abs(b)**2) / 2 + f * (abs(v)**2 + r * abs(q)**2) / 4.5
        balance.extend(abs(fine[:, 2] - initial - accumulated) / np.maximum(np.maximum(abs(fine[:, 2]), initial), abs(accumulated)))
    result.update(time_history_error=max(time_errors), time_work_error=float(max(balance)))

    probes = unpack_rows(evidence["derivation_checks"], "checks", ("kind",), [{"kind": k} for k in KINDS])
    errors = []
    for actual, expected in probes:
        a, work = work_probe(expected["kind"])
        errors.append(np.max(abs(complex_pairs(actual.get("evolution_matrix_EBQV"), (4, 4)) - a)))
        errors.append(np.max(abs(arr(actual.get("energy_pump_dissipation"), (3,)) - work)))
    result["state_and_work_error"] = float(max(errors))
    checks = [{"metric": k, "value": v, "passed": bool(v if isinstance(v, bool) else v <= cal[k]),
               "limit": True if isinstance(v, bool) else cal[k]} for k, v in result.items()]
    return checks


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--submission", type=Path, required=True)
    cli.add_argument("--calibration", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    args.out.mkdir()
    source = read(ROOT / "reference/reference.json")
    edges = read(ROOT / "reference/band_edge_audit.json")
    time = read(ROOT / "reference/energy_audit.json")
    cal = read(args.calibration)
    if not edges["pass"] or not time["pass"] or not read(ROOT / "reference/independent.json")["numeric_pass"]:
        raise RuntimeError("bound reference audits did not pass")
    try:
        d = read(args.submission)
        checks = check(d, {k: read(args.submission.parent / v) for k, v in d["evidence"].items()},
                       source, edges, time, cal)
    except (Invalid, KeyError, TypeError) as exc:
        grade = {"status": "invalid_submission", "passed": False, "reason": str(exc)}
    else:
        passed = all(row["passed"] for row in checks)
        grade = {"status": "numeric_pass" if passed else "physics_rejected", "passed": passed, "checks": checks}
    (args.out / "grade.json").write_text(json.dumps(grade, allow_nan=False) + "\n", encoding="utf-8")
    return 0 if grade["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
