"""Validate the public design and output layout without grading the device."""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import stat
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

import numpy as np


ROOT = Path("/app/submission")
SCHEMA = "new09-ridge-design-v1"
CASES = ("partner", "plain", "detuned")
EXHIBITS = ("field", "carrier", "time", "angle_rad", "mean_farfield")
DIMENSIONS = {"partner": 9, "plain": 5, "detuned": 9}
COLD = {"main_single", "main_pair", "join_pair",
        *(f"passive_single_{j}" for j in range(4)), *(f"passive_pair_{j}" for j in range(3))}


class InvalidProposal(ValueError):
    """A submission issue the participant can correct."""


def regular(path, max_bytes):
    item = path.lstat()
    if not stat.S_ISREG(item.st_mode) or not 0 < item.st_size <= max_bytes:
        raise InvalidProposal(f"Expected an ordinary nonempty file of bounded size: {path.name}")
    return path


def file_hash(path, max_bytes=150_000_000):
    with regular(path, max_bytes).open("rb") as handle:
        h = sha256()
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read(path):
    return json.loads(regular(path, 250_000).read_text(encoding="utf-8"))


def values(doc, key, n, lo, hi):
    group = doc.get(key)
    if not isinstance(group, list) or len(group) != n:
        raise InvalidProposal(f"{key} requires exactly {n} numbers")
    if not all(type(x) in (float, int) and math.isfinite(x) and lo <= x <= hi for x in group):
        raise InvalidProposal(f"{key} values must be finite and in [{lo}, {hi}]")
    return np.asarray(group, dtype=float)


def parse(path):
    doc = read(path)
    keys = ("partner_widths_um", "partner_gaps_um", "joining_gap_um", "partner_excess_decay")
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA or set(doc) != {"schema", *keys}:
        raise InvalidProposal("Use the design schema emitted by --init")
    w = values(doc, keys[0], 4, .66, 1.25)
    g = values(doc, keys[1], 3, .23, .90)
    join = doc[keys[2]]
    if type(join) not in (float, int) or not math.isfinite(join) or not .23 <= join <= .90:
        raise InvalidProposal("joining_gap_um must be in [0.23, 0.90]")
    loss = values(doc, keys[3], 4, .20, .90)
    return w, g, float(join), loss


def datafile(path, field_count):
    regular(path, 24_000_000)
    with ZipFile(path) as archive:
        members = archive.infolist()
        if (len(members) != len(EXHIBITS) or {x.filename for x in members} != {x+".npy" for x in EXHIBITS}
                or sum(x.file_size for x in members) > 30_000_000):
            raise InvalidProposal(f"Unexpected NPZ members in {path.name}")
    with np.load(path, allow_pickle=False) as raw:
        a, n, t, theta, f = (raw[name] for name in EXHIBITS)
        if not all(x.dtype.kind in "fci" and np.isfinite(x).all() for x in (a, n, t, theta, f)):
            raise InvalidProposal(f"Expected finite numerical arrays in {path.name}")
        if (a.dtype.kind != "c" or t.dtype.kind not in "fi" or t.ndim != 1
                or not 500 <= len(t) <= 10000 or not np.all(np.diff(t) > 0)
                or abs(t[0]) > 1e-8 or t[-1] < 6900 or t[-1] > 9200):
            raise InvalidProposal(f"Time and analytic field layout is invalid in {path.name}")
        if a.shape != (len(t), field_count) or n.shape != (len(t), 5) or n.dtype.kind == "c":
            raise InvalidProposal(f"Field or carrier dimensions do not match the physical array in {path.name}")
        if (theta.dtype.kind not in "fi" or theta.ndim != 1 or not 161 <= len(theta) <= 1001
                or not np.all(np.diff(theta) > 0) or abs(theta[0]+np.pi/3)>5.e-3
                or abs(theta[-1]-np.pi/3)>5.e-3):
            raise InvalidProposal(f"Invalid angular grid in {path.name}")
        if f.shape != theta.shape or f.dtype.kind == "c" or np.min(f) < 0:
            raise InvalidProposal(f"Invalid far-field intensity array in {path.name}")
    return path


def active_file(case, pump_id, seed_id):
    if case not in CASES or pump_id not in (1,2) or seed_id not in (1,2):
        raise InvalidProposal("Use partner/plain/detuned and pump and seed indices 1 or 2")
    return Path("active") / f"{case}_p{pump_id}_seed{seed_id}.npz"


def write_case(root, case, pump_id, seed_id, *, time, field, carrier, angle_rad, mean_farfield):
    """Validate a result in place before atomically replacing an earlier good case."""
    dest = Path(root) / active_file(case,pump_id,seed_id)
    folder = dest.parent
    folder.mkdir(parents=True,exist_ok=True)
    if folder.is_symlink():
        raise InvalidProposal("Use a normal active/ directory")
    temp = None
    try:
        with NamedTemporaryFile(dir=folder,prefix=".pending-",suffix=".npz",delete=False) as handle:
            temp = Path(handle.name)
            np.savez_compressed(handle,time=time,field=field,carrier=carrier,
                                angle_rad=angle_rad,mean_farfield=mean_farfield)
        datafile(temp,DIMENSIONS[case])
        temp.replace(dest)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return dest


def read_theory(path):
    doc = read(path)
    keys = ("full_frequency_hamiltonian_in_K", "first_threshold", "second_threshold")
    if not isinstance(doc, dict) or set(doc) != set(keys):
        raise InvalidProposal("Use the theory.json template")
    h = np.asarray(doc[keys[0]])
    if h.shape != (9, 9) or h.dtype.kind not in "fi" or not np.isfinite(h).all():
        raise InvalidProposal("Report a finite real 9 × 9 frequency Hamiltonian")
    first = doc[keys[1]]
    second = doc[keys[2]]
    if (type(first) not in (int, float) or not 0 < first <= .55 or
            (second is not None and (type(second) not in (int, float) or not first <= second <= .55))):
        raise InvalidProposal("Report dimensionless first and second pump thresholds")
    return h.astype(float), float(first), None if second is None else float(second)


def validate(root):
    parse(root / "design.json")
    read_theory(root / "theory.json")
    for folder in ("active", "meep", "source"):
        directory = root / folder
        if directory.is_symlink() or not directory.is_dir():
            raise InvalidProposal(f"Save the {folder}/ directory inside the submission")
    for case in CASES:
        for p_id in (1, 2):
            for s_id in (1, 2):
                datafile(root / active_file(case, p_id, s_id), DIMENSIONS[case])
    regular(root / "report.md", 500_000)
    sources = tuple(p for p in (root / "source").iterdir() if p.suffix == ".py")
    if not sources:
        raise InvalidProposal("Save your runnable analysis as regular .py files under source/")
    for source in sources:
        regular(source, 2_000_000)
    meta = read(root / "meep" / "metadata.json")
    if (not isinstance(meta,dict) or meta.get("solver_schema")!="new09-meep-ridge-v1"
            or meta.get("candidate_sha256") != file_hash(root / "design.json")):
        raise InvalidProposal("Rerun registered Meep for your changed design")
    members = meta.get("raw_members_sha256")
    reads = meta.get("physical_readout")
    if not isinstance(members,dict) or set(members)!=COLD or not isinstance(reads,dict) or set(reads)!=COLD:
        raise InvalidProposal("Missing the registered Meep field members")
    for label, digest in members.items():
        if file_hash(root / "meep" / (label + ".npz")) != digest:
            raise InvalidProposal("Keep the registered Meep arrays unchanged")
    return meta


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=ROOT)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--init", action="store_true")
    mode.add_argument("--design-only", action="store_true")
    opts = cli.parse_args()
    if opts.init:
        opts.root.mkdir(exist_ok=True, parents=True)
        baseline = {"schema": SCHEMA, "partner_widths_um": [None] * 4,
                    "partner_gaps_um": [None] * 3, "joining_gap_um": None,
                    "partner_excess_decay": [None] * 4}
        with (opts.root / "design.json").open("x", encoding="utf-8") as out:
            json.dump(baseline, out, indent=2)
        with (opts.root / "theory.json").open("x", encoding="utf-8") as out:
            json.dump({"full_frequency_hamiltonian_in_K": [[None]*9 for _ in range(9)],
                       "first_threshold": None, "second_threshold": None}, out, indent=2)
        for directory in ("active", "source"):
            (opts.root / directory).mkdir(exist_ok=True)
        print("Created blank design.json and theory.json, active/ and source/. Existing files have been preserved.")
        return
    (parse(opts.root / "design.json") if opts.design_only else validate(opts.root))
    print("Public validation complete.")


if __name__ == "__main__":
    try:
        main()
    except (InvalidProposal, ValueError, OSError) as error:
        raise SystemExit(str(error))
