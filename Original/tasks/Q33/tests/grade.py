"""Binary Q33 grader for the stopped submission and the host solver proof."""

import hashlib
import json
from pathlib import Path
import stat
import sys

TESTS = Path(__file__).resolve().parent
sys.path.insert(0,str(TESTS))
sys.path.insert(0,"/app/public")
from physics import measured_book, observation_checks, theoretical_book, theorem_checks, pairs_agree
from simulate_design import SOLVER, VERSION, manifest, sha
from validate import PROTOCOL_PATH, inspect, read


PROOF = Path("/run/photonics-required-solver-use.json")
STUDY_SHA = "e451c000726a699aae99f5aca54561a56ef2ddaa323e24d2ee6615d2f9b574b3"
HEX = frozenset("0123456789abcdef")


def protected(root):
    info=PROOF.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid!=0 or stat.S_IMODE(info.st_mode)!=0o600:
        raise RuntimeError("protected metadata permissions differ from the native binding")
    proof=read(PROOF)
    candidate=sha(root/"design.json")
    attempt=proof.get("attempt",{})
    if (proof.get("schema")!="photonics-required-solver-use-v1" or proof.get("candidate_sha256")!=candidate
        or attempt.get("geometry_sha256")!=candidate):
        raise RuntimeError("protected solver receipt is not bound to the stopped submission")
    entries=proof.get("receipts")
    if not isinstance(entries,list) or len(entries)>128:
        raise RuntimeError("invalid receipt list from the host")
    if not entries and attempt.get("status") in ("failure","diagnose_nonzero"):
        raise RuntimeError("protected Maxwell-Bloch path failed")
    _,raw_sha=manifest(root/"cases")
    expected={"candidate_sha256":candidate,"solver":"Maxwell-Bloch","version":VERSION,
              "contract_sha256":sha(PROTOCOL_PATH),"binary_sha256":sha(SOLVER),"raw_manifest_sha256":raw_sha}
    valid=sum(
        row.get("origin") in ("codex_cli_mcp","oracle_control")
        and isinstance(row.get("receipt_sha256"),str) and len(row["receipt_sha256"])==64
        and set(row["receipt_sha256"])<=HEX
        and all(row.get(k)==v for k,v in expected.items())
        for row in entries)
    return attempt.get("status")=="complete" and valid>0,valid


def physics(root,study,author):
    errors=inspect(root)
    gates={"submission_protocol":not errors}
    if errors:
        return gates,{"protocol_errors":errors}
    try:
        measured=measured_book(root)
    except (ValueError,OSError,IndexError) as exc:
        return {**gates,"readable_stopped_fields":False},{"field_error":str(exc)}
    a=read(root/"answer.json")
    gates.update(theorem_checks(a,theoretical_book(study)))
    gates.update(observation_checks(a,measured,study))
    for name,row in measured["observations"].items():
        gates[f"{name}/independent_author_comparison"] = all(pairs_agree(x,y) for x,y in
            zip(row["autonomous"],author["observations"][name]["autonomous"],strict=True))
    return gates,{"measured":measured}


def main():
    logs=Path("/logs/verifier")
    logs.mkdir(parents=True,exist_ok=True)
    root=Path("/app/submission")
    selected=(TESTS/"private/drive_band.json").read_bytes() if (TESTS/"private/drive_band.json").is_file() else None
    code=0
    try:
        if selected is None or hashlib.sha256(selected).hexdigest()!=STUDY_SHA:
            raise RuntimeError("private harmonic evidence missing or modified")
        study=json.loads(selected)
        author=read(TESTS/"private/author_observations.json")
        checks,details=physics(root,study,author)
        physical=all(checks.values())
        proof_pass,proof_count=(protected(root) if checks.get("submission_protocol") else (False,0))
        checks["protected_maxwell_bloch"]=proof_pass
        report={"status":"graded","reward":int(physical and proof_pass),"physics_reward":int(physical),
                "required_solver_pass":proof_pass,"required_solver_receipts":proof_count,
                "gates":checks,"details":details}
    except (ValueError,KeyError,TypeError,RuntimeError,OSError,AssertionError) as exc:
        report={"status":"VerificationFault","reward":None,"reason":str(exc)}
        code=2
    reward=logs/"reward.txt"
    if report["reward"] is None:
        reward.unlink(missing_ok=True)
    else:
        reward.write_text(str(report["reward"])+"\n")
    (logs/"diagnostics.json").write_text(json.dumps(report,allow_nan=False,indent=2)+"\n")
    return code


if __name__=="__main__":
    raise SystemExit(main())
