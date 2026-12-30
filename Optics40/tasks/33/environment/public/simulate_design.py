"""Replay the declared 18 Maxwell–Bloch trajectories through the registered tool."""

import concurrent.futures
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate import FILENAME, PROTOCOL, PROTOCOL_PATH, design


VERSION = "ee0f5cc0082b139f8b199e584757985c9bbf5a190b42af49aad084aeeb3b2114"
SOLVER = Path("/usr/local/bin/maxwell-bloch")


def sha(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1 << 20), b""):
            value.update(part)
    return value.hexdigest()


def specs(name, seed):
    cfg = PROTOCOL["cases"][name]
    keys = ("device", "cells", "w_atom", "gamma_perp", "gamma_parallel", "stop", "noise_start",
            "dt_fraction", "inversion_noise")
    return {**{k: PROTOCOL[k] for k in keys}, "drive": PROTOCOL["initial_drive"], "pump": cfg["pump"],
            "polarization_noise": cfg["noise"], "seed": seed, "stride": PROTOCOL["cells"] // 10,
            "injected_w": PROTOCOL["w_atom"]}


def manifest(folder):
    result = {}
    if folder.is_symlink():
        raise ValueError("the cases folder must be a real directory")
    for name, case in PROTOCOL["cases"].items():
        base = folder / name
        if base.is_symlink():
            raise ValueError(f"linked case directory {name}")
        for seed in case["seeds"]:
            sub = base / str(seed)
            if sub.is_symlink():
                raise ValueError(f"linked trajectory directory {name}/{seed}")
            for key in FILENAME:
                p = sub / key
                if p.is_symlink() or not p.is_file() or not 0 < p.stat().st_size <= 90_000_000:
                    raise ValueError(f"invalid raw member {name}/{seed}/{key}")
                result[f"{name}/{seed}/{key}"] = sha(p)
    blob = json.dumps(result, sort_keys=True, separators=(",", ":")).encode()
    return result, hashlib.sha256(blob).hexdigest()


def simulate(root):
    design(root / "design.json")
    request = sha(root / "design.json")
    cases = root / "cases"
    cases.mkdir(exist_ok=True)
    if cases.is_symlink():
        raise ValueError("the cases folder must be a real directory")
    for name in PROTOCOL["cases"]:
        folder = cases / name
        folder.mkdir(exist_ok=True)
        if folder.is_symlink():
            raise ValueError(f"linked case directory {name}")
    scratch = Path(tempfile.mkdtemp(prefix=".q34_", dir=root))

    def integrate(pair):
        name, seed = pair
        cfg = specs(name, seed)
        pending = scratch / f"{name}_{seed}"
        pending.mkdir(mode=0o700)
        command = [str(SOLVER), "--out", str(pending / "field")]
        for key, value in cfg.items():
            command.extend(("--" + key.replace("_", "-"), str(value)))
        begin = time.monotonic()
        with (pending / "solver.log").open("xb") as stream:
            child = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT,
                                   timeout=480)
        millis = round((time.monotonic() - begin) * 1000)
        if child.returncode:
            raise RuntimeError(f"{name}/{seed} Maxwell–Bloch returned {child.returncode}")
        (pending / "receipt.json").write_text(json.dumps({"parameters": cfg, "wall_ms": millis, "returncode": 0}) + "\n")
        target = cases / name / str(seed)
        if target.exists() or target.is_symlink():
            target.rename(scratch / f"previous_{name}_{seed}")
        pending.rename(target)
        return f"{name}/{seed}", millis

    plan = [(name, seed) for name, case in PROTOCOL["cases"].items() for seed in case["seeds"]]
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        completed = dict(pool.map(integrate, plan))
    if sha(root / "design.json") != request:
        raise ValueError("the study request changed during the registered simulation")
    files, manifest_sha = manifest(cases)
    shutil.rmtree(scratch)
    return {"solver": "Maxwell-Bloch", "solver_version": VERSION, "schema": PROTOCOL["schema"],
            "candidate_sha256": request, "contract_sha256": sha(PROTOCOL_PATH), "binary_sha256": sha(SOLVER),
            "raw_manifest_sha256": manifest_sha, "files": files, "completed_case_wall_ms": completed}


if __name__ == "__main__":
    try:
        receipt = simulate(Path("/app/submission"))
    except ValueError as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(42)
    print(json.dumps(receipt, separators=(",", ":"), allow_nan=False))
