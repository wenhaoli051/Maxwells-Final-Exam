"""Bind the stopped declarative submission to the historical scientific grader."""
import json
import math
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import zipfile


TESTS = Path("/tests")
SUBMISSION = Path("/app/submission")
LOGS = Path("/logs/verifier")
LIMIT = 16 * 1024 * 1024


class InvalidSubmission(Exception):
    pass


def strict_pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise InvalidSubmission("duplicate JSON member")
        result[key] = value
    return result


def reject_constant(_):
    raise InvalidSubmission("nonfinite JSON constant")


def finite_float(token):
    result = float(token)
    if not math.isfinite(result):
        raise InvalidSubmission("nonfinite JSON number")
    return result


def regular(relative, limit=LIMIT):
    if not isinstance(relative, str) or "\\" in relative or ":" in relative or "\0" in relative:
        raise InvalidSubmission("invalid relative path")
    path = PurePosixPath(relative)
    if path.is_absolute() or not path.parts or ".." in path.parts:
        raise InvalidSubmission("path escapes submission")
    current = SUBMISSION
    for part in path.parts:
        current /= part
        if current.is_symlink():
            raise InvalidSubmission("symbolic links are not submission evidence")
    if not current.is_file() or not 0 < current.stat().st_size <= limit:
        raise InvalidSubmission("missing, empty or oversized evidence")
    return current


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=strict_pairs,
                          parse_constant=reject_constant, parse_float=finite_float)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise InvalidSubmission("invalid or deeply nested JSON") from exc


def npz_uncompressed_bytes(path):
    from numpy.lib import format as np_format

    try:
        with zipfile.ZipFile(path) as archive:
            members = archive.infolist()
            if not 1 <= len(members) <= 128 or len({m.filename for m in members}) != len(members):
                raise InvalidSubmission("invalid NPZ member count or names")
            total = sum(m.file_size for m in members)
            if total > 64 * 1024 * 1024:
                raise InvalidSubmission("expanded NPZ exceeds 64 MiB")
            for member in members:
                if PurePosixPath(member.filename).name != member.filename or not member.filename.endswith(".npy"):
                    raise InvalidSubmission("unexpected NPZ member name")
                with archive.open(member) as payload:
                    version = np_format.read_magic(payload)
                    shape, _, dtype = np_format._read_array_header(payload, version, max_header_size=10000)
                    if dtype.hasobject or math.prod(shape) * dtype.itemsize != member.file_size - payload.tell():
                        raise InvalidSubmission("object array or inconsistent NPY data length")
            return total
    except (ValueError, EOFError, RuntimeError, zipfile.BadZipFile) as exc:
        raise InvalidSubmission("invalid NPZ evidence") from exc


def finish(status, reason, score, extra=None):
    details = {"status": status, "reason": reason, "score": score}
    if extra is not None:
        details["numerical_grade"] = extra
    (LOGS / "details.json").write_text(json.dumps(details, allow_nan=False) + "\n")
    if score is not None:
        (LOGS / "reward.txt").write_text(f"{score}\n")
        return 0
    print(f"VerificationFault: {reason}", file=sys.stderr)
    return 2


def main():
    LOGS.mkdir(parents=True, exist_ok=True)
    if not (SUBMISSION / "submission.json").exists() and not (SUBMISSION / "submission.json").is_symlink():
        return finish("no_submission", "missing submission.json", 0)
    try:
        source = regular("submission.json", 4 * 1024 * 1024)
        declaration = load_json(source)
        if declaration == {}:
            return finish("empty_submission", "empty declaration", 0)
        regular("report.md", 1024 * 1024).read_text(encoding="utf-8")
        if not isinstance(declaration, dict) or not isinstance(declaration.get("evidence"), dict):
            raise InvalidSubmission("expected a declarative evidence object")
        evidence = [regular(value) for value in declaration["evidence"].values()]
        if sum(path.stat().st_size for path in evidence) > 64 * 1024 * 1024:
            raise InvalidSubmission("aggregate evidence exceeds 64 MiB")
        expanded = 0
        for path in evidence:
            if path.suffix == ".json":
                load_json(path)
            elif path.suffix == ".npz":
                expanded += npz_uncompressed_bytes(path)
        if expanded > 64 * 1024 * 1024:
            raise InvalidSubmission("aggregate expanded NPZ exceeds 64 MiB")
    except (InvalidSubmission, UnicodeError) as exc:
        return finish("invalid_submission", str(exc), 0)
    except OSError:
        return finish("VerificationFault", "stopped workspace could not be read", None)

    output = LOGS / "trusted-grade"
    try:
        process = subprocess.run(
            [sys.executable, "-B", str(TESTS / "trusted_grader.py"), "--submission", str(source),
             "--calibration", str(TESTS / "calibration.json"), "--out", str(output)],
            cwd=TESTS, env={"PATH": os.defpath, "OPENBLAS_NUM_THREADS": "1",
                            "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"},
            timeout=1350, check=False,
        )
        grade = load_json(output / "grade.json")
    except (OSError, subprocess.TimeoutExpired, InvalidSubmission):
        return finish("VerificationFault", "trusted grader failed to publish its result", None)
    status = grade.get("status") if isinstance(grade, dict) else None
    if status == "numeric_pass" and process.returncode == 0 and grade.get("passed") is True:
        return finish(status, None, 1, grade)
    if status in {"empty_submission", "invalid_submission", "physics_rejected"} and process.returncode == 1:
        return finish(status, grade.get("reason"), 0, grade)
    # The historical artifact parser returns exit 2 for some invalid inputs.
    if status == "invalid_submission" and process.returncode == 2:
        return finish(status, grade.get("reason"), 0, grade)
    return finish("VerificationFault", "trusted grader did not finish with a recognized verdict", None, grade)


if __name__ == "__main__":
    raise SystemExit(main())
