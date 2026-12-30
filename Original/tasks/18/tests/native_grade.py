"""Harbor entrypoint accepts only the protected post-stop replay files."""

from hashlib import sha256
import json
from pathlib import Path
import re
import stat
import sys

sys.path[:0]=["/tests","/app/public"]
from check_submission import candidate
from grade_impl import evaluate

PRIVATE=Path("/tests/private")
PROOF=Path("/run/new08-replay")
SUBMISSION=Path("/app/submission")
LOGS=Path("/logs/verifier")
IMAGE="sha256:129de6966aa9d5da61b8203418f6dc1f4315e9a97573561980e5484b8466c724"
RESOURCES={"NetworkMode":"none","ReadonlyRootfs":True,"Memory":2*2**30,
           "MemorySwap":2*2**30,"NanoCpus":10**9,"PidsLimit":64}
MOUNTS=["/app/public","/candidate","/data/observation.npz","/trusted/export_result.py"]


def digest(p):
    if p.is_symlink():
        raise RuntimeError("protected file unexpectedly linked")
    return sha256(p.read_bytes()).hexdigest()


def replay_receipt():
    receipt=PROOF/"TRUSTED_REPLAY.json"
    st=receipt.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_uid!=0 or stat.S_IMODE(st.st_mode)!=0o600:
        raise RuntimeError("protected receipt requires verifier-only 0600 root ownership")
    proof=json.loads(receipt.read_bytes())
    if proof["stopped_snapshot_sha256"]!=digest(Path("/run/q14-stopped-snapshot.json")):
        raise RuntimeError("replay is not bound to this stopped submission")
    return proof


def checked_results(proof):
    manifest=PRIVATE/"blind_manifest.json"
    truth=json.loads(manifest.read_bytes())
    if (proof["observable_only_candidate_runtime"] is not True or proof["challenge_manifest_sha256"]!=digest(manifest)
            or proof["protocol_sha256"]!=digest(Path("/app/public/protocol.json"))
            or set(proof["per_case"])!=set(truth["cases"])):
        raise RuntimeError("replay not bound to this private qualification or protocol")
    current={p.name for p in SUBMISSION.glob("*.py") if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*\.py",p.name)}
    if set(proof["candidate_snapshot"])!=current|{"design.json","report.md"}:
        raise RuntimeError("candidate snapshot differs from the submitted tree")
    for name,d in proof["candidate_snapshot"].items():
        if digest(SUBMISSION/name)!=d:
            raise RuntimeError("replay used stale candidate sources")
    for name,case in proof["per_case"].items():
        if (case["input_sha256"]!=truth["cases"][name]["input_sha256"] or case["image"]!=IMAGE
                or case["resources"]!=RESOURCES or case["read_only_inputs"]!=MOUNTS
                or case["solver_exit"] not in (0,42,124)):
            raise RuntimeError("invalid protected per-acquisition replay record")
        result=PROOF/"results"/f"{name}.npz"
        if case["result_sha256"] is not None and (case["solver_exit"]!=0 or digest(result)!=case["result_sha256"]):
            raise RuntimeError("replay result does not match its protected digest")
        if case["result_sha256"] is None and result.exists():
            raise RuntimeError("unexpected private result file")
    return PROOF/"results"


def main():
    LOGS.mkdir(exist_ok=True,parents=True)
    exit_code=0
    try:
        candidate(SUBMISSION)
    except (ValueError,OSError,TypeError,KeyError) as error:
        result={"status":"invalid_submission","reward":0,"checks":{"format":False},"reason":str(error)}
    else:
        try:
            proof=replay_receipt()
            if "invalid_submission" in proof:
                result={"status":"invalid_submission","reward":0,"checks":{"format":False},
                        "reason":proof["invalid_submission"]}
            else:
                result=evaluate(PRIVATE,checked_results(proof))
        except (ValueError,KeyError,OSError,TypeError,RuntimeError,OverflowError) as error:
            exit_code=2
            result={"status":"VerificationFault","reward":None,"reason":str(error)}
    reward=LOGS/"reward.txt"
    if result["reward"] is None:
        reward.unlink(missing_ok=True)
    else:
        reward.write_text(str(result["reward"])+"\n",encoding="utf-8")
    (LOGS/"grade.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    return exit_code


if __name__=="__main__":
    raise SystemExit(main())
