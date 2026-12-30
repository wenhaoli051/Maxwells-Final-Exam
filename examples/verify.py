"""Verify a selected case download. Optionally regrade one sealed submission."""
import argparse
import csv
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]


def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(test, message):
    if not test:
        raise SystemExit(message)


def check_bundle(package, entry, dest):
    require(package.name == entry["file"], "Use the original archive name.")
    require(package.stat().st_size == entry["bytes"] and digest(package) == entry["sha256"],
            "Wrong file, version or archive digest.")
    contents = entry["members"]
    with zipfile.ZipFile(package) as z:
        require(len(z.namelist()) == len(contents) and set(z.namelist()) == set(contents),
                "Archive member mismatch.")
        if dest:
            dest.mkdir(mode=0o700, parents=True, exist_ok=False)
        for name, expected in contents.items():
            part = PurePosixPath(name)
            require(not part.is_absolute() and ".." not in part.parts and "\\" not in name
                    and ":" not in name and (z.getinfo(name).external_attr >> 16) & 0o170000 == 0o100000,
                    "Unexpected archive path or file type.")
            with z.open(name) as f:
                require(hashlib.file_digest(f,"sha256").hexdigest() == expected,"Digest mismatch for "+name)
            if dest:
                file = dest / part
                file.parent.mkdir(parents=True, exist_ok=True)
                with z.open(name) as src, file.open("xb") as dst:
                    shutil.copyfileobj(src, dst)
    print("Verified", package.name, "and all", len(contents), "files.")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archive", type=Path)
    ap.add_argument("--extract", type=Path, help="New directory outside the checkout")
    ap.add_argument("--grade", type=str, choices=["claude-fable","gpt-astra"],
                    help="Also run the original independent verifier. Requires --extract and --out.")
    ap.add_argument("--out", type=Path, help="New grading directory outside the checkout")
    a = ap.parse_args()
    spec = json.loads((ROOT / "examples/archives.json").read_bytes())
    entry = next((r for r in spec if r["file"] == a.archive.name), None)
    require(entry, "Unknown archive.")
    q = str(entry["task"])
    dest = a.extract.resolve() if a.extract else None
    output = a.out.resolve() if a.out else None
    if dest:
        require(not dest.exists() and not dest.is_relative_to(ROOT), "Choose an unused external extraction path.")
    if a.grade or output:
        require(a.grade in entry["models"] and dest and output, "Use a model in this case, --extract and --out.")
        require(not output.exists() and not output.is_relative_to(ROOT)
                and not output.is_relative_to(dest) and not dest.is_relative_to(output), "Choose a separate new grading path.")
    with (ROOT/"Optics40/results/trials.csv").open(encoding="utf-8-sig",newline="") as f:
        scores = {r["model_key"]:int(r["effective_score"]) for r in csv.DictReader(f) if r["number"]==q}
    for model, value in entry["models"].items():
        require(scores[model] == value, "Historical score mismatch for "+model)
    check_bundle(a.archive, entry, dest)
    print("Task",q,"published scores:",entry["models"])
    if not a.grade:
        print("Integrity and score lookup only. No simulation was run.")
        return
    case = dest / q / a.grade
    cmd = [sys.executable, "-I", "-B", str(ROOT/"grade.py"), q,
           "--submission", str(case/"submission"), "--out", str(output)]
    if q in ("22","15"):
        cmd += ["--proofs", str(case/"proofs")]
    result = subprocess.run(cmd, cwd=ROOT, check=False)
    report = output/"result.json"
    require(result.returncode == 0 and report.is_file(), "Replay incomplete. No score assigned.")
    reward = json.loads(report.read_bytes()).get("reward")
    require(reward in (0,1), "Missing replay verdict. No score assigned.")
    print("Replay reward:", reward, "published:", scores[a.grade])
    require(reward == scores[a.grade], "Mismatch. Inspect the fresh grading directory and version.")


if __name__ == "__main__":
    main()

