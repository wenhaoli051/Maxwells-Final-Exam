"""Re-evaluate a stopped Q05 design with the private vector Maxwell scorer."""
import json
import math
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import trusted_grader_interface as contract


ROOT = Path(__file__).resolve().parent
SUBMISSION = Path("/app/submission")
LOG = Path("/logs/verifier")
CALIBRATION = ROOT / "calibration.author_test.json"
EXPECTED_IMAGE = {"input_Ex.npy": (32, 32), "output_E.npy": (2, 32, 32)}
ACCEPTED_RESULT = {"numeric_pass": 1, "physics_rejected": 0, "empty_submission": 0, "invalid_submission": 0}


def bounded(path, limit=4_000_000):
    try:
        meta = path.lstat()
    except FileNotFoundError:
        raise contract.SubmissionError(f"Missing {path.name}") from None
    if not stat.S_ISREG(meta.st_mode) or not 0 < meta.st_size <= limit:
        raise contract.SubmissionError(f"{path.name} must be a nonempty bounded regular file")


def real(value):
    if type(value) not in (int, float) or not -1e15 < value < 1e15:
        raise contract.SubmissionError("Expected a bounded finite numeric value")
    return float(value)


def check_bands(path):
    data = contract.load(path)
    rows = data["heldout_bands"]
    if not isinstance(rows, list) or not 4 <= len(rows) <= 12:
        raise contract.SubmissionError("Supply four to twelve held-out complex roots")
    for key in ("A", "B", "C"):
        re, im = data["effective_coefficients"][key]
        real(re)
        real(im)
    general_directions = set()
    claimed = set()
    for row in rows:
        radius, phi = real(row["radius"]), real(row["phi"])
        rf, imf = map(real, row["root"])
        if not 0 < radius <= .006 or not 0 < rf < 1 or not -1 < imf < 0:
            raise contract.SubmissionError("Held-out roots must be within the working disk and outgoing")
        direction = phi % (math.pi / 2)
        direction = min(direction, math.pi / 2 - direction)
        if 1e-8 < direction < math.pi / 4 - 1e-8:
            general_directions.add(round(direction, 8))
        fingerprint = (radius, round(direction, 10), rf, imf)
        if fingerprint in claimed:
            raise contract.SubmissionError("Duplicate held-out data")
        claimed.add(fingerprint)
    if len(general_directions) < 2:
        raise contract.SubmissionError("At least two distinct general directions are required")


def check_image(path):
    with zipfile.ZipFile(path) as archive:
        items = archive.infolist()
        names = [item.filename for item in items]
        if (not set(EXPECTED_IMAGE) <= set(names) or len(names) != len(set(names)) or len(names) > 32
                or sum(item.file_size for item in items) > 32 * 1024**2):
            raise contract.SubmissionError("Wrong or oversized image archive")
        for name, expected in EXPECTED_IMAGE.items():
            info = archive.getinfo(name)
            if info.flag_bits & 1:
                raise contract.SubmissionError("Encrypted image member")
            with archive.open(info) as stream:
                version = np.lib.format.read_magic(stream)
                reader = {(1, 0): np.lib.format.read_array_header_1_0,
                          (2, 0): np.lib.format.read_array_header_2_0}.get(version)
                if reader is None:
                    raise contract.SubmissionError("Use standard NPY image headers")
                shape, _, dtype = reader(stream, max_header_size=10_000)
                if (shape != expected or dtype.kind not in "fc" or dtype.itemsize > 32
                        or stream.tell() + math.prod(shape) * dtype.itemsize != info.file_size):
                    raise contract.SubmissionError("Wrong image shape, numeric dtype or byte count")
    with np.load(path, allow_pickle=False) as arrays:
        for name in EXPECTED_IMAGE:
            value = arrays[name.removesuffix(".npy")]
            if not np.isfinite(value).all() or np.max(abs(value)) > 1e100:
                raise contract.SubmissionError("Nonfinite or unsafe complex image")


def validate_public_claims():
    for name in ("report.md", "reproduce.py", "submission.json"):
        bounded(SUBMISSION / name)
    data = contract.load(SUBMISSION / "submission.json")
    contract.validate(data, contract.load(ROOT / "submission.schema.json"))
    if data["geometry"] == data["control_geometry"]:
        raise contract.SubmissionError("The same-symmetry comparison must change geometry")
    for path in data["evidence"].values():
        relative = Path(path)
        if relative.is_absolute() or ".." in relative.parts:
            raise contract.SubmissionError("Evidence must remain inside the submission")
        for parent in reversed((relative, *relative.parents)):
            if (SUBMISSION / parent).is_symlink():
                raise contract.SubmissionError("Do not use symlinks in evidence paths")
    files = contract.evidence_files(data, SUBMISSION)
    check_bands(Path(files["complex_bands"]["path"]))
    check_image(Path(files["vector_image"]["path"]))


def run():
    try:
        validate_public_claims()
    except (ValueError, TypeError, KeyError, IndexError, AttributeError, zipfile.BadZipFile, EOFError,
            OverflowError, RecursionError, UnicodeError, contract.SubmissionError) as exc:
        return {"status": "invalid_submission", "score": 0, "protocol_valid": False,
                "physical_valid": None, "reason": str(exc)}

    with tempfile.TemporaryDirectory() as work:
        dest = Path(work) / "grade"
        process = subprocess.run([sys.executable, "-B", str(ROOT / "trusted_grader_interface.py"),
                                  "--submission", str(SUBMISSION / "submission.json"),
                                  "--calibration", str(CALIBRATION), "--out", str(dest)],
                                 capture_output=True, timeout=1650)
        if (dest / "grade.json").is_file():
            report = json.loads((dest / "grade.json").read_bytes())
            for item in dest.iterdir():
                if item.is_file() and item.name != "grade.json":
                    (LOG / item.name).write_bytes(item.read_bytes())
        else:
            raise RuntimeError("Trusted RCWA produced no grade")
    state = report.get("status")
    expected_exit = 0 if state == "numeric_pass" else 1
    if state not in ACCEPTED_RESULT or process.returncode != expected_exit:
        raise RuntimeError(f"Trusted RCWA did not return a scientific verdict ({state})")
    report["score"] = ACCEPTED_RESULT[state]
    report["protocol_valid"] = state in ("numeric_pass", "physics_rejected")
    report["physical_valid"] = (state == "numeric_pass") if report["protocol_valid"] else None
    return report


def main():
    LOG.mkdir(parents=True, exist_ok=True)
    try:
        details = run()
    except Exception as exc:
        details = {"status": "VerificationFault", "score": None, "reason": type(exc).__name__ + ": " + str(exc)}
    (LOG / "details.json").write_text(json.dumps(details, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    if details["score"] not in (0, 1):
        return 2
    (LOG / "reward.txt").write_text(f'{details["score"]}\n', encoding="ascii")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
