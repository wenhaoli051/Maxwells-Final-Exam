"""Native binary grader, physical replay and authenticated Meep activity."""

from hashlib import sha256
import json
from pathlib import Path
import stat
import sys
from tempfile import TemporaryDirectory

import meep
from meep import _meep
import numpy as np
from scipy.spatial import cKDTree


sys.path.insert(0,"/app/public")
sys.path.insert(0,"/tests/physics_solver")
from validate import validate
from verifier_trefoil_r2 import evaluate


ROOT=Path("/app/submission")
LOGS=Path("/logs/verifier")
PROOF=Path("/run/photonics-required-solver-use.json")


def sha(path):
    with path.open("rb") as stream:
        state=sha256()
        for block in iter(lambda: stream.read(1<<20),b""):
            state.update(block)
    return state.hexdigest()


def solver_proof(root):
    info=PROOF.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid!=0 or stat.S_IMODE(info.st_mode)!=0o600:
        raise RuntimeError("Meep use receipt lacks native verifier ownership")
    proof=json.loads(PROOF.read_bytes())
    candidate=sha(root/"layout.npy")
    attempt=proof["attempt"]
    if (proof["candidate_sha256"]!=candidate or proof["schema"]!="photonics-required-solver-use-v1"
            or attempt.get("geometry_sha256")!=candidate):
        raise RuntimeError("Meep use receipt does not match the stopped layout")
    if not proof["receipts"]:
        if attempt.get("status") in ("failure","diagnose_nonzero"):
            raise RuntimeError("protected Meep replay failed")
        return False
    raw=root/"meep_calibration.npz"
    metadata=root/"calibration_manifest.json"
    if (not raw.is_file() or not metadata.is_file() or raw.is_symlink() or metadata.is_symlink()
            or raw.stat().st_size>128_000_000 or metadata.stat().st_size>40_000):
        return False
    contract=sha(Path("/app/public/hologram.json"))
    expected={"candidate_sha256":candidate,"solver":"Meep","version":str(meep.__version__),
              "binary_sha256":sha(Path(_meep.__file__)),"raw_manifest_sha256":sha(raw),"contract_sha256":contract}
    return attempt["status"]=="complete" and any(
        row.get("origin") in ("codex_cli_mcp","oracle_control") and all(row.get(k)==v for k,v in expected.items())
        for row in proof["receipts"])


def grade():
    try:
        errors=validate(ROOT)
        claim=json.loads((ROOT/"zero_line.json").read_bytes()) if not errors else None
    except (ValueError,TypeError,IndexError,KeyError,OSError,OverflowError,RecursionError) as error:
        errors=[str(error)]
    if errors:
        return {"status":"invalid_submission","reward":0,"physics_reward":0,"required_solver_pass":False,
                "checks":{"submission_protocol":False},"diagnostic":errors}
    authentic=solver_proof(ROOT)
    with TemporaryDirectory(prefix="trusted-trefoil-",dir=LOGS) as scratch:
        raw=Path(scratch)/"fresh.npz"
        report=evaluate(ROOT/"layout.npy",archive=raw)
        with np.load(raw,allow_pickle=False) as verified:
            closest=verified["r100_closed_line"] if "r100_closed_line" in verified else None
        if closest is None:
            error=None
        else:
            declared=np.asarray(claim["coordinates"],dtype=float)[:,[2,1,0]]
            direct=cKDTree(closest).query(declared)[0]
            reverse=cKDTree(declared).query(closest)[0]
            error=float(max(np.quantile(direct,.95),np.quantile(reverse,.95)))
    report["declared_line_bidirectional_p95_error"]=error
    line_matches=claim["closed"] is True and error is not None and error<=.14
    physical=report["reward"]==1 and line_matches
    return {**report,"status":"graded","reward":int(physical and authentic),
            "required_solver_pass":authentic,"physics_reward":int(physical),
            "checks":{**report["checks"],"submission_protocol":True,"authentic_meep_calibration":authentic,
                      "submitted_closed_zero_line_matches":line_matches}}


def main():
    meep.verbosity(0)
    LOGS.mkdir(exist_ok=True,parents=True)
    try:
        result=grade()
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,AssertionError) as exc:
        result={"status":"VerificationFault","reward":None,"reason":str(exc)}
    (LOGS/"grade.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    if result["reward"] is not None:
        (LOGS/"reward.txt").write_text(str(result["reward"])+"\n",encoding="utf-8")
    return 2 if result["reward"] is None else 0


if __name__=="__main__":
    raise SystemExit(main())
