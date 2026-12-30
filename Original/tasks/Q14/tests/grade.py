"""Independently score one Q14 prescription. Verifier faults have no reward."""

import argparse
import json
import math
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import time


TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS))
from validate_prescription import object_with_unique_keys, reject_constant, validate


class SubmissionError(ValueError):
    """Missing or malformed candidate data."""


def read_submission(directory, spec):
    try:
        dir_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            descriptor = os.open("prescription.json", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                                 dir_fd=dir_fd)
        finally:
            os.close(dir_fd)
        with os.fdopen(descriptor, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > 32768:
                raise SubmissionError("prescription.json must be a regular file of at most 32768 bytes")
            payload = stream.read(32769)
        if len(payload) > 32768:
            raise SubmissionError("prescription.json exceeds 32768 bytes")
        data = json.loads(payload.decode("utf-8-sig"), object_pairs_hook=object_with_unique_keys,
                          parse_constant=reject_constant)
        validate(data, spec)
    except (OSError, ValueError, OverflowError, RecursionError) as error:
        raise SubmissionError(str(error)) from error
    return payload


def atomic_write(path, payload):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
        file.write(payload)
        os.fchmod(file.fileno(), 0o644)
        temporary = file.name
    os.replace(temporary, path)


def write_json(path, value):
    atomic_write(path, (json.dumps(value, indent=2, allow_nan=False) + "\n").encode())


def resolve(record, path):
    value = record
    for key in path.split("."):
        value = value[int(key)] if isinstance(value, list) else value[key]
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"Verifier metric {path} is not finite")
    return value


def gates(record, limits):
    checks = {}
    for name, definition in limits.items():
        value = resolve(record, definition["metric"])
        bounds = {key: definition[key] for key in ("min", "max") if key in definition}
        if not bounds:
            raise ValueError(f"Missing bound for {name}")
        passed = bounds.get("min", -math.inf) <= value <= bounds.get("max", math.inf)
        checks[name] = {"value": value, **bounds, "passed": passed}
    return checks


def verify(payload, config, logs):
    with tempfile.TemporaryDirectory(prefix="q14-verify-") as temporary:
        directory = Path(temporary)
        candidate = directory / "prescription.json"
        candidate.write_bytes(payload)
        output = directory / "physics.json"
        command = [
            sys.executable, "-I", "-B", str(TESTS / "verify_optics.py"),
            "--prescription", str(candidate), "--spec", str(TESTS / "spec_grading.json"),
            "--out", str(output), "--pupil-grid", str(config["pupil_grid"]),
            "--angular-grid", str(config["angular_grid"]),
        ]
        if config["perturbations"]:
            command += ["--perturbations", str(TESTS / "perturbations.json"),
                        "--tolerance-pupil-grid", str(config["tolerance_pupil_grid"]),
                        "--tolerance-fields", *map(str, config["tolerance_fields_deg"])]
        result = subprocess.run(command, capture_output=True, timeout=config["solver_timeout_s"],
                                cwd=directory, check=False)
        (logs / "trace_stdout.log").write_bytes(result.stdout)
        (logs / "trace_stderr.log").write_bytes(result.stderr)
        if result.returncode != 0 or not output.is_file():
            raise RuntimeError(f"Independent optics verifier exited {result.returncode}")
        record = json.loads(output.read_bytes(), parse_constant=reject_constant)
        if record.get("schema") != "q14-verification-v1" or type(record.get("valid")) is not bool:
            raise ValueError("Invalid verifier output schema")
        return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--submission", type=Path, default=Path("/app/submission"))
    parser.add_argument("--logs", type=Path, default=Path("/logs/verifier"))
    args = parser.parse_args()
    args.logs.mkdir(parents=True, exist_ok=True)
    (args.logs / "reward.txt").unlink(missing_ok=True)
    start = time.monotonic()
    try:
        config = json.loads((TESTS / "thresholds.json").read_bytes(), parse_constant=reject_constant)
        if (config["schema"] != "q14_binary_thresholds_v1" or not config["gates"]
                or (config["perturbations"] and not config["tolerance_gates"])):
            raise ValueError("Invalid grader configuration")
        spec = json.loads((TESTS / "spec.json").read_bytes(), parse_constant=reject_constant)
        geometry_fields = ("min_abs_radius_mm", "clear_semidiameter_mm", "conic", "max_abs_a4_per_mm3",
                           "max_abs_a6_per_mm5", "glass_vertex_thickness_mm", "air_vertex_gap_mm",
                           "max_lens_vertex_track_mm", "stop_semidiameter_mm")
        if (spec["schema"] != "q14_optical_spec_v1" or not spec["glass_catalog"]
                or any(key not in spec["geometry"] for key in geometry_fields)):
            raise ValueError("Invalid trusted prescription specification")
        physics = verify(read_submission(args.submission, spec), config, args.logs)
        write_json(args.logs / "physics.json", physics)
        if physics["valid"]:
            checks = gates(physics, config["gates"])
            if config["perturbations"]:
                observed = physics["tolerances"]
                expected = json.loads((TESTS / "perturbations.json").read_bytes())
                if [case["name"] for case in observed] != [case["name"] for case in expected]:
                    raise ValueError("Incomplete or mislabelled tolerance results")
                for case in observed:
                    if type(case.get("valid")) is not bool:
                        raise ValueError("Missing tolerance validity")
                    prefix = case["name"]
                    checks[f"{prefix}:geometry_and_trace"] = {"passed": case["valid"]}
                    if case["valid"]:
                        checks.update({f"{prefix}:{key}": value
                                       for key, value in gates(case, config["tolerance_gates"]).items()})
            score = int(all(value["passed"] for value in checks.values()))
            record = {"status": "evaluated", "reward": score, "gates": checks}
        else:
            if physics.get("kind") not in {"invalid_prescription", "optically_invalid"}:
                raise ValueError("Unrecognized invalid-physics result")
            record = {"status": physics["kind"], "reason": physics["reason"], "reward": 0}
    except SubmissionError as error:
        record = {"status": "invalid_submission", "reason": str(error), "reward": 0}
    except (OSError, ValueError, KeyError, IndexError, TypeError, RuntimeError, OverflowError,
            subprocess.TimeoutExpired) as error:
        record = {"status": "VerificationFault", "reason": str(error), "reward": None}
    record["wall_seconds"] = time.monotonic() - start
    write_json(args.logs / "grading.json", record)
    if record["reward"] is None:
        print(record["reason"], file=sys.stderr)
        return 2
    atomic_write(args.logs / "reward.txt", f'{record["reward"]}\n'.encode())
    print(f'Q14 {record["status"]}, reward={record["reward"]}, wall={record["wall_seconds"]:.3f}s')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
