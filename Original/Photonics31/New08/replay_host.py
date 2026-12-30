"""Trusted host adaptor for post-stop blind candidate execution."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import queue
import re
import stat
import subprocess
import threading
from time import monotonic


IMAGE="sha256:129de6966aa9d5da61b8203418f6dc1f4315e9a97573561980e5484b8466c724"
LIMIT=480_000
HERE=Path(__file__).resolve().parent
PUBLIC=HERE.parents[1]/"tasks/New08/environment/public"


def hash_file(path):
    with path.open("rb") as source:
        code=sha256()
        for part in iter(lambda:source.read(1<<20),b""):
            code.update(part)
    return code.hexdigest()


def checked(command,timeout=10):
    return subprocess.check_output(command,text=True,timeout=timeout).strip()


def snapshot(source,destination,stopped_rows=None):
    for name,cap in {"recover.py":200_000,"design.json":24_000,"report.md":200_000}.items():
        p=source/name
        if p.is_symlink() or not p.is_file() or not 0<p.stat().st_size<=cap:
            raise ValueError(f"invalid required candidate file {name}")
    plan=json.loads((source/"design.json").read_bytes())
    if not isinstance(plan,dict) or any(not isinstance(plan.get(k),str) or not plan[k].strip() for k in
            ("demultiplexing","signed_lag","confidence_rule","matched_budget_control")):
        raise ValueError("missing required receiver design fields")
    children=[p for p in source.glob("*.py") if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*\.py",p.name)]
    if len(children)>12:
        raise ValueError("too many top-level Python sources")
    if sum(p.lstat().st_size for p in children)>1_500_000:
        raise ValueError("aggregate Python source exceeds the registered bound")
    inputs=sorted([*children,source/"design.json",source/"report.md"])
    archive={}
    for old in inputs:
        if not old.is_file() or old.is_symlink() or not 0<old.stat().st_size<=200_000:
            raise ValueError(f"invalid source {old.name}")
        with os.fdopen(os.open(old,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),"rb") as source:
            info=os.fstat(source.fileno())
            if not stat.S_ISREG(info.st_mode) or not 0<info.st_size<=200_000:
                raise ValueError(f"invalid source {old.name}")
            src=source.read(200_001)
        digest=sha256(src).hexdigest()
        if stopped_rows is not None:
            row=stopped_rows.get(old.name,{})
            if row.get("kind")!="file" or row.get("bytes")!=len(src) or row.get("sha256")!=digest:
                raise RuntimeError("VerificationFault: replay source differs from stopped snapshot")
        target=destination/old.name
        with target.open("xb") as output:
            output.write(src)
        target.chmod(0o644)
        archive[old.name]=digest
    return archive


def closed_result(container):
    process=subprocess.Popen(["docker","start","-a",container],stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    result=queue.Queue(maxsize=1)
    def limited_read():
        result.put(process.stdout.read(LIMIT+1))
    worker=threading.Thread(target=limited_read,daemon=True)
    worker.start()
    try:
        raw=result.get(timeout=60)
        if len(raw)>LIMIT:
            return 42,b""
        return process.wait(timeout=5),raw
    except (queue.Empty,subprocess.TimeoutExpired):
        return 124,b""
    finally:
        try:
            process.wait(timeout=.2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
        if process.stdout:
            process.stdout.close()


def one(name,stopped,observation,output):
    identity=checked(["docker","image","inspect",IMAGE,"--format","{{.Id}}"])
    if identity!=IMAGE:
        raise RuntimeError("VerificationFault: exact replay image unavailable")
    observed=str(observation.resolve())
    mounts={"candidate":(str(stopped.resolve()),"/candidate"),
            "protocol":(str(PUBLIC.resolve()),"/app/public"),
            "observation":(observed,"/data/observation.npz"),
            "exporter":(str((HERE/"export_result.py").resolve()),"/trusted/export_result.py")}
    options=["docker","create","--pull=never","--name",name,"--network","none","--read-only",
             "--cap-drop","ALL","--security-opt","no-new-privileges","--user","65534:65534",
             "--cpus","1","--memory","2g","--memory-swap","2g","--pids-limit","64",
             "--tmpfs","/tmp:rw,nosuid,nodev,noexec,size=64m,mode=1777",
             "-e","HOME=/tmp","-e","OMP_NUM_THREADS=1","-e","OPENBLAS_NUM_THREADS=1","-e","MKL_NUM_THREADS=1"]
    for source,destination in mounts.values():
        options.extend(("-v",source+":"+destination+":ro"))
    command=[*options,"--entrypoint","/opt/em-suite/bin/em-fem-python",IMAGE,"-I","-B","/trusted/export_result.py"]
    container=checked(command,timeout=25)
    start=monotonic()
    try:
        current=json.loads(checked(["docker","inspect",container]))[0]
        caps=current["HostConfig"]
        expected={"NetworkMode":"none","ReadonlyRootfs":True,"Memory":2*2**30,"MemorySwap":2*2**30,
                  "NanoCpus":10**9,"PidsLimit":64}
        volume={(m["Source"],m["Destination"],m["RW"]) for m in current["Mounts"] if m["Type"]=="bind"}
        if (any(caps.get(k)!=v for k,v in expected.items()) or current["Image"]!=IMAGE
                or current["Config"]["User"]!="65534:65534" or ("ALL" not in caps.get("CapDrop",[]))
                or volume!={(a,b,False) for a,b in mounts.values()}
                or any(m["Type"] not in ("bind","tmpfs") for m in current["Mounts"])
                or not any("no-new-privileges" in opt for opt in caps.get("SecurityOpt",[]))):
            raise RuntimeError("VerificationFault: replay container isolation differs from contract")
        code,raw=closed_result(container)
        if code not in (0,42,124):
            raise RuntimeError(f"VerificationFault: replay export exit {code}")
        if code==0 and raw:
            with output.open("xb") as target:
                target.write(raw)
        return {"solver_exit":code,"wall_s":monotonic()-start,
                "result_sha256":hash_file(output) if output.is_file() else None,
                "image":IMAGE,"resources":expected,"read_only_inputs":sorted(b for a,b in mounts.values())}
    finally:
        checked(["docker","rm","-f",container],timeout=20)


def replay(submission,observations,authority,out,trial,stopped_proof=None):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,42}",trial):
        raise ValueError("invalid trial identifier")
    out.mkdir(mode=0o700)
    stopped=out/"stopped"
    staged=out/"results"
    stopped.mkdir(mode=0o755)
    stopped.chmod(0o755)
    staged.mkdir(mode=0o700)
    receipt=out/"TRUSTED_REPLAY.json"
    binding={} if stopped_proof is None else {"stopped_snapshot_sha256":hash_file(stopped_proof)}
    stopped_rows=None
    if stopped_proof is not None:
        record=json.loads(stopped_proof.read_bytes())
        if record.get("host_artifact_path")!=str(submission) or record["post_collection_agent_state"]["Running"]:
            raise RuntimeError("VerificationFault: replay requires the same stopped submission")
        stopped_rows={row["path"]:row for row in record["artifact_entries"]}
    try:
        hashes=snapshot(submission,stopped,stopped_rows)
    except ValueError as error:
        receipt.write_text(json.dumps({**binding,"trial_id":trial,"invalid_submission":str(error)})+"\n",
                           encoding="utf-8")
        receipt.chmod(0o600)
        return
    manifest=json.loads(authority.read_bytes())
    case_data={}
    for label,spec in manifest["cases"].items():
        if not re.fullmatch(r"acquisition_[0-9]{2}",label):
            raise RuntimeError("VerificationFault: invalid case in trusted manifest")
        observation=observations/f"{label}.npz"
        if observation.is_symlink() or not observation.is_file() or hash_file(observation)!=spec["input_sha256"]:
            raise RuntimeError("VerificationFault: blind observation digest mismatch")
        case_receipt=one("new08-"+trial+"-"+label,stopped,observation,staged/f"{label}.npz")
        case_data[label]={"input_sha256":spec["input_sha256"],**case_receipt}
    protocol=hash_file(PUBLIC/"protocol.json")
    result={**binding,"trial_id":trial,"observable_only_candidate_runtime":True,"candidate_snapshot":hashes,
            "protocol_sha256":protocol,"challenge_manifest_sha256":hash_file(authority),
            "per_case":case_data}
    receipt.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    receipt.chmod(0o600)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    for name in ("submission","observations","authority","output"):
        cli.add_argument(name,type=Path)
    cli.add_argument("trial")
    args=cli.parse_args()
    replay(args.submission,args.observations,args.authority,args.output,args.trial)
