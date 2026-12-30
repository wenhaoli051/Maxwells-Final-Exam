"""Run blind optical reconstruction after the submission is stopped and hashed."""

import asyncio
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import stat
import subprocess
import threading


IMAGE="sha256:129de6966aa9d5da61b8203418f6dc1f4315e9a97573561980e5484b8466c724"
PYTHON="/opt/em-suite/bin/em-fem-python"
ROOT=Path(__file__).resolve().parent
PUBLIC=ROOT.parents[1]/"tasks/New04/environment/public"
MAX_BYTES=480_000
REQUIRED={"mask.json","reconstruct.py","forward.py","design.py","report.md"}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def docker(*args):
    return subprocess.check_output(["docker",*args],timeout=20,text=True).strip()


def staged_submission(record,destination):
    source=Path(record["host_artifact_path"])
    rows={row["path"]:row for row in record["artifact_entries"]}
    code={name for name in rows if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*\.py",name)}
    if not REQUIRED<=rows.keys() or len(code)>16:
        raise ValueError("missing required submission or too many source files")
    names=REQUIRED|code
    destination.mkdir(mode=0o755)
    destination.chmod(0o755)
    raw_size=0
    for name in sorted(names):
        row=rows[name]
        size=row.get("bytes",0)
        limit=24_000 if name=="mask.json" else 2_000_000
        if row["kind"]!="file" or not 0<size<=limit:
            raise ValueError(f"invalid stopped source {name}")
        with os.fdopen(os.open(source/name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),"rb") as f:
            info=os.fstat(f.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size!=size:
                raise RuntimeError("VerificationFault: stopped source changed")
            raw=f.read(limit+1)
        if digest(raw)!=row["sha256"]:
            raise RuntimeError("VerificationFault: stopped source hash changed")
        raw_size+=size
        if raw_size>4_000_000:
            raise ValueError("aggregate stopped source exceeds 4 MB")
        (destination/name).write_bytes(raw)
        (destination/name).chmod(0o644)
    return {name:rows[name]["sha256"] for name in names}


def isolated_container(name,uid,resources,mounts,entry):
    cpus,gib=resources
    if docker("image","inspect",IMAGE,"--format","{{.Id}}")!=IMAGE:
        raise RuntimeError("VerificationFault: missing original optics image")
    opts=["create","--pull=never","--name",name,"--network","none","--read-only","--cap-drop","ALL","--user",uid,
          "--security-opt","no-new-privileges","--cpus",str(cpus),"--memory",f"{gib}g",
          "--memory-swap",f"{gib}g","--pids-limit","64","--tmpfs","/tmp:rw,nosuid,nodev,noexec,size=128m,mode=1777",
          "-e","TMPDIR=/tmp","-e","HOME=/tmp","-e","OMP_NUM_THREADS=1","-e","OPENBLAS_NUM_THREADS=1",
          "-e","MKL_NUM_THREADS=1"]
    for src,target,mode in mounts:
        opts.extend(("-v",f"{src}:{target}:{mode}"))
    identity=docker(*opts,"--entrypoint",PYTHON,IMAGE,*entry)
    try:
        row=json.loads(docker("inspect",identity))[0]
        host=row["HostConfig"]
        required={"NetworkMode":"none","ReadonlyRootfs":True,"NanoCpus":int(cpus*1e9),
                  "Memory":gib*2**30,"MemorySwap":gib*2**30,"PidsLimit":64}
        binds={(v["Source"],v["Destination"],v["RW"]) for v in row["Mounts"] if v["Type"]=="bind"}
        expected={(str(a),b,c=="rw") for a,b,c in mounts}
        if (row["Image"]!=IMAGE or row["Config"]["User"]!=uid or binds!=expected
                or any(host[key]!=value for key,value in required.items()) or "ALL" not in host["CapDrop"]
                or not any("no-new-privileges" in item for item in host["SecurityOpt"])
                or any(v["Type"] not in ("bind","tmpfs") for v in row["Mounts"])):
            raise RuntimeError("VerificationFault: optics replay isolation does not match plan")
        return identity,required
    except BaseException:
        docker("rm","-f",identity)
        raise


def launch_and_read(container):
    proc=subprocess.Popen(["docker","start","-a",container],stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    pending=queue.Queue(maxsize=1)
    threading.Thread(target=lambda:pending.put(proc.stdout.read(MAX_BYTES+1)),daemon=True).start()
    try:
        blob=pending.get(timeout=60)
        if len(blob)>MAX_BYTES:
            return 42,b""
        return proc.wait(timeout=5),blob
    except (queue.Empty,subprocess.TimeoutExpired):
        return 124,b""
    finally:
        try:
            proc.wait(timeout=.25)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
        proc.stdout.close()


def put_python(name,mode,stage,protected):
    worker=ROOT/"private/camera_runtime"
    ports=[(worker,"/trusted","ro"),(stage,"/candidate","ro"),(protected,"/protected","rw")]
    args=["-B","/trusted/camera_grade_worker.py",mode]
    identity,limits=isolated_container(name,"0:0",(1,4),ports,args)
    try:
        with (protected/f"{mode}.log").open("xb") as log:
            status=subprocess.run(["docker","start","-a",identity],stdin=subprocess.DEVNULL,
                                  stdout=log,stderr=subprocess.STDOUT,timeout=120,check=False).returncode
        if status:
            raise RuntimeError(f"VerificationFault: independent optical {mode} exited {status}")
        return limits
    finally:
        docker("rm","-f",identity)


def replay_case(name,mode,stage,source,out):
    ports=[(ROOT/"camera_export.py","/entry/camera_export.py","ro"),(stage,"/candidate","ro"),
           (PUBLIC,"/app/public","ro"),(source,"/input/frame.npy","ro")]
    identity,limits=isolated_container(name,"65534:65534",(1,4),ports,["-I","-B","/entry/camera_export.py",mode])
    try:
        status,raw=launch_and_read(identity)
        if status not in (0,42,124):
            raise RuntimeError(f"VerificationFault: candidate optical wrapper exit {status}")
        if status==0 and raw:
            with out.open("xb") as f:
                f.write(raw)
        return {"exit":status,"input_sha256":digest(source.read_bytes()),"output_sha256":digest(raw) if raw and status==0 else None,
                "mode":mode,"resources":limits}
    finally:
        docker("rm","-f",identity)


def prepare_host(trial,receipt):
    record=json.loads(receipt.read_bytes())
    if (Path(record["host_artifact_path"])!=trial/"artifacts/submission"
            or record["post_collection_agent_state"]["Running"]):
        raise RuntimeError("VerificationFault: optical replay requires a matching stopped source")
    room=trial/"protected_camera_replay"
    room.mkdir(mode=0o700)
    room.chmod(0o733)
    stage=room/"candidate"
    proof={"stop_sha256":digest(receipt.read_bytes()),"image":IMAGE,"camera_pixels":56}
    try:
        proof["candidate_sha256"]=staged_submission(record,stage)
        mask=json.loads((stage/"mask.json").read_bytes())
        rows=mask["lenslets"]
        if not isinstance(rows,list) or not 5<=len(rows)<=9 or any(
                not isinstance(row,dict) or set(row)!={"cx","cy","qx","qy","qxy","bx","by"}
                or any(type(x) not in (int,float) or not abs(x)<=50 for x in row.values())
                or row["cx"]**2+row["cy"]**2>=1 for row in rows):
            raise ValueError("invalid numeric mask parameters")
    except (ValueError,KeyError,TypeError,RecursionError) as error:
        proof["independent_grade"]={"status":"invalid_submission","reward":0,"gates":{"format":False},"reason":str(error)}
    else:
        prefix="new04-"+digest(str(trial).encode())[:20]
        proof["prepare_resources"]=put_python(prefix+"-prepare","prepare",stage,room)
        if not (room/"GRADE.json").exists():
            outputs=room/"results"
            outputs.mkdir()
            challenge=room/"challenge"
            tasks=[("forward",challenge/"points.npy",outputs/"psfs.npy")]
            tasks.extend(("reconstruct",p,outputs/f"{p.stem}.json") for p in sorted(challenge.glob("frame_*.npy")))
            if len(tasks)!=6:
                raise RuntimeError("VerificationFault: incomplete private optical challenge")
            proof["case_receipts"]={}
            for number,(mode,source,output) in enumerate(tasks):
                if source.stat().st_uid == os.geteuid(): source.chmod(0o644)
                elif not (source.stat().st_mode & 0o004): raise RuntimeError("Worker input not readable by sandbox")
                proof["case_receipts"][output.name]=replay_case(prefix+f"-{number}",mode,stage,source,output)
            proof["grade_resources"]=put_python(prefix+"-grade","grade",stage,room)
        proof["independent_grade"]=json.loads((room/"GRADE.json").read_bytes())
    result=room/"TRUSTED_CAMERA_GRADE.json"
    result.write_text(json.dumps(proof,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    result.chmod(0o600)
    return result


async def prepare(trial,receipt):
    return await asyncio.to_thread(prepare_host,trial,receipt)
