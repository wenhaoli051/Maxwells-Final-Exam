"""Run Meep on the submitted ridge geometry and save registered field evidence."""

import argparse
import json
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ridge_calibration import measure, mp
from validate import InvalidProposal, ROOT, file_hash, parse


def structures(widths, gaps, joining_gap):
    # Include the isolated active ridge to establish the shared frequency origin.
    candidates = {
        "main_single": ([1.], []),
        "main_pair": ([1., 1.], [.40]),
        "join_pair": ([1., widths[0]], [joining_gap]),
    }
    for j, width in enumerate(widths):
        candidates[f"passive_single_{j}"] = ([width], [])
    for j, gap in enumerate(gaps):
        candidates[f"passive_pair_{j}"] = (list(widths[j:j+2]), [gap])
    return candidates


def registered_calibration(root, area):
    design = root / "design.json"
    candidate = file_hash(design)
    widths, gaps, joining_gap, _ = parse(design)
    config = structures(widths, gaps, joining_gap)
    if area.is_symlink() or not area.is_dir():
        raise InvalidProposal("Use an ordinary Meep output directory")
    mp.verbosity(0)
    running = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="meep-cold-", dir=area) as tmp:
        staging = Path(tmp)
        observations, members = {}, {}
        for name, (w, g) in config.items():
            result = staging / f"{name}.npz"
            observations[name] = measure(w, g, 60, result)
            members[name] = file_hash(result)
        if file_hash(design) != candidate:
            raise InvalidProposal("design.json changed while Meep was running")
        payload = {"solver_schema": "new09-meep-ridge-v1", "solver": "Meep",
                   "meep_version": mp.__version__, "candidate_sha256": candidate,
                   "resolution": 60, "actual_meep_runs": len(config),
                   "wall_s": time.monotonic() - running,
                   "raw_members_sha256": members, "physical_readout": observations}
        metadata = staging / "metadata.json"
        metadata.write_text(json.dumps(payload, indent=2, allow_nan=False)+"\n", encoding="utf-8")
        for name in [*(k+".npz" for k in members), "metadata.json"]:
            (staging / name).replace(area / name)
    return {"schema": "new09-meep-ridge-v1", "solver": "Meep", "solver_version": mp.__version__,
            "candidate_sha256": candidate, "metadata_sha256": file_hash(area / "metadata.json"),
            "raw_members_sha256": members, "meep_runs": len(config)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=ROOT)
    opts = cli.parse_args()
    area = opts.root / "meep"
    area.mkdir(exist_ok=True)
    print(json.dumps(registered_calibration(opts.root, area), allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (InvalidProposal, OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(42)
