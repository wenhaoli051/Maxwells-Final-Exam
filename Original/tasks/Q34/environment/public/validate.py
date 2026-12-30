"""Initialize and check the Q34 submission shape before the deadline."""

import argparse
import json
import math
from pathlib import Path


PROTOCOL_PATH = Path(__file__).with_name("protocol.json")
PROTOCOL = json.loads(PROTOCOL_PATH.read_bytes())
FILENAME = ("field_trace.csv", "field_inversion.csv", "field_status.txt", "receipt.json")
DESIGN = {"study": PROTOCOL["schema"]}
MATRIX_FIELDS = ("intensity_jacobian", "phase_coupling", "intrinsic_covariance_slope",
                 "amplitude_mediated_slope", "covariance_slope", "uncoupled_covariance_slope")


def read(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"missing or linked file {path.name}")
    return json.loads(path.read_bytes())


def design(path):
    if read(path) != DESIGN:
        raise ValueError("initialize the registered study request with validate.py --init")


def shape(value, dimensions):
    if not dimensions:
        return type(value) in (int, float) and math.isfinite(value)
    return (isinstance(value, list) and len(value) == dimensions[0]
            and all(shape(v, dimensions[1:]) for v in value))


def inspect(root):
    try:
        design(root / "design.json")
        theory, diffusion = [read(root / f"{name}.json") for name in ("theory", "diffusion")]
    except (ValueError, OSError) as error:
        return [str(error)]
    if not isinstance(theory, dict) or not isinstance(diffusion, dict):
        return ["theory.json and diffusion.json must contain JSON objects"]
    errors = []
    if not shape(theory.get("thresholds"), (2,)):
        errors.append("theory.thresholds needs two finite interacting pump thresholds")
    for name, case in PROTOCOL["cases"].items():
        n = case["mode_count"]
        raw = root / "cases" / name
        for seed in case["seeds"]:
            if not all((raw / str(seed) / f).is_file() for f in FILENAME):
                errors.append(f"required actual simulation {name}/{seed} absent")
        spec = {"pole_frequencies": (n,), "modal_powers": (n,), "stationary_residual": (),
                "complex_pole_derivative": (n, n, 2), **{k: (n, n) for k in MATRIX_FIELDS}}
        errors.extend(invalid(theory.get(name), f"theory.{name}", spec))
        fit = diffusion.get(name)
        if not isinstance(fit, dict):
            errors.append(f"diffusion.{name} missing")
            continue
        for side in ("right", "left"):
            spec = {"bands": (n,), "cutoff": (), "lags": (len(case["lags"]),),
                    "lag_covariance": (len(case["lags"]), n, n), "covariance_slope": (n, n),
                    "interval_95": (2, n, n), "angular_fwhm": (n,)}
            errors.extend(invalid(fit.get(side), f"diffusion.{name}.{side}", spec))
    scaling = diffusion.get("half_over_full_angular_width")
    errors.extend(invalid(scaling, "diffusion.half_over_full_angular_width", {"right": (2,), "left": (2,)}))
    conclusion = diffusion.get("cross_covariance_resolution")
    if not isinstance(conclusion, dict) or any(
        conclusion.get(side) not in ("positive", "negative", "unresolved") for side in ("right", "left")
    ):
        errors.append("state the full-noise cross-covariance resolution for each facet")
    if not (root / "report.md").is_file() or (root / "report.md").stat().st_size == 0:
        errors.append("explain the physics in report.md")
    sources = root / "theory_source"
    if not sources.is_dir() or not any(p.is_file() for p in sources.iterdir()):
        errors.append("save runnable source in theory_source/")
    return errors


def invalid(obj, title, specification):
    if not isinstance(obj, dict):
        return [f"{title} is absent"]
    return [f"{title}.{key} expected finite numeric shape {dims}" for key, dims in specification.items()
            if not shape(obj.get(key), dims)]


def init(root):
    for name in ("cases", "theory_source"):
        (root / name).mkdir(parents=True, exist_ok=True)
    for name, value in (("design", DESIGN), ("theory", {}), ("diffusion", {})):
        p = root / f"{name}.json"
        if not p.exists():
            p.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    (root / "report.md").touch(exist_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--init", action="store_true")
    parser.add_argument("--submission", type=Path, default=Path("/app/submission"))
    args = parser.parse_args()
    if args.init:
        init(args.submission)
    errors = inspect(args.submission)
    print("\n".join(errors) if errors else "Submission shape and required files complete.")
    raise SystemExit(0 if args.init or not errors else 1)
