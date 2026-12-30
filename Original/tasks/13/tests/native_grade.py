"""Harbor bridge for the independently recomputed 56-pixel optics result."""

from hashlib import sha256
import json
from pathlib import Path
import stat


ROOT=Path("/run")
SUBMISSION=Path("/app/submission")
LOGS=Path("/logs/verifier")
IMAGE="sha256:129de6966aa9d5da61b8203418f6dc1f4315e9a97573561980e5484b8466c724"


def protected(path):
    info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid!=0 or stat.S_IMODE(info.st_mode)!=0o600:
        raise RuntimeError("optical proof requires verifier-only root ownership")
    return path.read_bytes()


def grade():
    proof=json.loads(protected(ROOT/"new04-camera-grade.json"))
    stop=protected(ROOT/"q14-stopped-snapshot.json")
    if (proof["stop_sha256"]!=sha256(stop).hexdigest() or proof["image"]!=IMAGE or proof["camera_pixels"]!=56):
        raise RuntimeError("optical receipt does not match the stopped snapshot and camera")
    result=proof["independent_grade"]
    if result["reward"]==1:
        rows=json.loads(stop)["artifact_entries"]
        snapshot={x["path"]:x for x in rows}
        for name,expected in proof["candidate_sha256"].items():
            member=SUBMISSION/name
            if (Path(name).name!=name or member.is_symlink() or snapshot[name]["sha256"]!=expected
                    or sha256(member.read_bytes()).hexdigest()!=expected):
                raise RuntimeError("protected optics execution differs from the actual verifier artifact")
        if len(proof["case_receipts"])!=6 or not all(row["exit"]==0 and row["output_sha256"]
                                                     for row in proof["case_receipts"].values()):
            raise RuntimeError("incomplete protected optical response")
    result["trusted_camera_grade_receipt_sha256"]=sha256(protected(ROOT/"new04-camera-grade.json")).hexdigest()
    return result


def main():
    LOGS.mkdir(exist_ok=True,parents=True)
    try:
        result=grade()
    except (OSError,KeyError,TypeError,ValueError,RuntimeError) as error:
        result={"status":"VerificationFault","reward":None,"reason":str(error)}
    if result["reward"] is not None:
        (LOGS/"reward.txt").write_text(str(result["reward"])+"\n",encoding="utf-8")
    (LOGS/"grade.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    return 2 if result["reward"] is None else 0


if __name__=="__main__":
    raise SystemExit(main())
