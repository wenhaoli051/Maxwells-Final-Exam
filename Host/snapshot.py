"""Receipt chain for a new Optics40 trial on a trusted Linux Docker host.

Use a new private trial directory outside all container mounts. Collect only
after the solver has stopped, then finalize the tool records and stage them.
The live verifier records its actual Docker resource limits before starting.
This module neither imports the answer nor awards points.
"""
import datetime
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess as sp
import sys
import tarfile
import tempfile

SOLVER = frozenset("New01 New02 New06 New09 New10 New11 Q11 Q14 Q16 Q24 Q27 Q30 Q33 Q34 Q35".split())
PROJECT = frozenset(("Q01", "New03"))
NEED_SNAPSHOT = PROJECT | {"Q24", "New10", "New11"}
LIVE = SOLVER | PROJECT
SNAP = "trusted_submission_snapshot.json"
START = "trusted_verifier_start.json"
SNAP_KEY = "q14-stopped-snapshot.json"
START_KEY = "q14-verifier-start.json"
TOOLS = "trusted_required_solver_use.json"
FINAL = "trusted_student_execution_final.json"
MAX_ENTRIES = 16384
MAX_FILE = 8 * 1024**3
LIMITS = ("NanoCpus", "CpuQuota", "CpuPeriod", "Memory", "MemorySwap", "PidsLimit",
          "StorageOpt", "NetworkMode", "PidMode", "DeviceRequests", "CpusetCpus")
HEX = re.compile("[a-f0-9]{64}")


def _need(value, message):
    if not value:
        raise ValueError(message)


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _hook():
    return _digest(Path(__file__).read_bytes())


def _host(path):
    path = Path(path).absolute()
    _need(path.resolve(strict=True) == path and path.is_dir(), "Noncanonical host directory")
    info = path.stat()
    _need(info.st_uid in (0, os.geteuid()) and not info.st_mode & 0o022,
          "Use a trusted private host directory")
    return path


def _write(path, data, mode=0o600):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        os.fchmod(stream.fileno(), mode)


def _proof(path):
    st = path.lstat()
    _need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_uid in (0, os.geteuid())
          and not st.st_mode & 0o022 and 0 < st.st_size <= 64 * 1024**2,
          "Unsafe host receipt " + path.name)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        _need(os.path.samestat(st, os.fstat(f.fileno())), "Receipt changed")
        raw = f.read(st.st_size + 1)
    _need(len(raw) == st.st_size and isinstance(json.loads(raw), dict), "Invalid host receipt")
    return raw


def _inspect(cid):
    _need(HEX.fullmatch(cid), "Use a full container ID")
    fmt = '{"Id":{{json .Id}},"Image":{{json .Image}},"State":{{json .State}},' \
          '"HostConfig":{{json .HostConfig}},"Mounts":{{json .Mounts}},' \
          '"RestartCount":{{json .RestartCount}}}'
    d = json.loads(sp.check_output(["docker", "inspect", "--type", "container", "--format", fmt, cid],
                                   stdin=sp.DEVNULL, timeout=30))
    _need(d["Id"] == cid and re.fullmatch("sha256:[a-f0-9]{64}", d["Image"]), "Wrong Docker identity")
    _need(d["HostConfig"]["NetworkMode"] == "none" and not d["HostConfig"]["Privileged"],
          "Use the isolated local Docker environment")
    return d


def _metadata(obs):
    return dict(container_id=obs["Id"], actual_image_id=obs["Image"],
                actual_resource_limits={key: obs["HostConfig"].get(key) for key in LIMITS})


def _stopped(obs):
    state = obs["State"]
    _need(state["Status"] == "exited" and state["Running"] is False and state["Pid"] == 0
          and not state["Paused"] and not state["Restarting"], "Agent has not stopped")
    return state


def _extract(stream, target):
    """Read Docker's archive without extracting links, permissions, or devices."""
    seen = set()
    with tarfile.open(fileobj=stream, mode="r|") as tf:
        for item in tf:
            path = PurePosixPath(item.name)
            _need(not path.is_absolute() and ".." not in path.parts and "\\" not in item.name
                  and "\0" not in item.name, "Unsafe submission path")
            if not path.parts and item.isdir():
                continue
            _need(path.parts and path not in seen and len(seen) < MAX_ENTRIES,
                  "Duplicate or excessive submission entries")
            seen.add(path)
            child = target / path
            if item.isdir():
                child.mkdir(mode=0o700, parents=True, exist_ok=True)
                continue
            _need(item.isfile() and not item.issparse() and 0 <= item.size <= MAX_FILE,
                  "Submission entries must be ordinary files and directories")
            child.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with tf.extractfile(item) as src, child.open("xb") as dst:
                shutil.copyfileobj(src, dst, length=1024 * 1024)
                _need(dst.tell() == item.size, "Short submission read")


def _inventory(root):
    _need(root.resolve(strict=True) == root and root.is_dir(), "Missing frozen submission")
    rows = []
    for p in sorted(root.rglob("*")):
        info = p.lstat()
        _need(p.resolve() == p and len(rows) < MAX_ENTRIES, "Linked or excessive inventory")
        row = dict(path=p.relative_to(root).as_posix(), nlink=info.st_nlink,
                   mode=stat.S_IMODE(info.st_mode), mtime_ns=info.st_mtime_ns)
        if stat.S_ISDIR(info.st_mode):
            row.update(kind="directory")
        else:
            _need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= MAX_FILE,
                  "Unsafe artifact file")
            with os.fdopen(os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as src:
                _need(os.path.samestat(info, os.fstat(src.fileno())), "File replaced")
                row.update(kind="file", bytes=info.st_size,
                           sha256=hashlib.file_digest(src, "sha256").hexdigest())
            last = p.lstat()
            _need(os.path.samestat(info, last) and info.st_size == last.st_size
                  and info.st_mtime_ns == last.st_mtime_ns and info.st_ctime_ns == last.st_ctime_ns,
                  "Artifact changed while hashing")
        rows.append(row)
    return sorted(rows, key=lambda row: row["path"])


def _files(rows):
    return {r["path"]: (r["bytes"], r["sha256"]) for r in rows if r["kind"] == "file"}


def capture(q, trial, cid, source="/app/submission"):
    """Export one stopped Docker container into a new, private trial subdirectory."""
    trial = _host(trial)
    _need(source in ("/app/submission", "/app/output") and
          (q not in LIVE or source == "/app/submission"), "Unexpected submission root")
    obs = _inspect(cid)
    state = _stopped(obs)
    for mount in obs["Mounts"]:
        dst = PurePosixPath(mount["Destination"])
        _need(not (dst.is_relative_to(source) or PurePosixPath(source).is_relative_to(dst)),
              "The local submission must reside in the stopped container")
    artifacts = trial / "artifacts"
    artifacts.mkdir(mode=0o700, exist_ok=True)
    _host(artifacts)
    root = artifacts / "submission"
    root.mkdir(mode=0o700)
    with tempfile.TemporaryFile(dir=trial) as stream:
        sp.run(["docker", "cp", cid + ":" + source + "/.", "-"], stdin=sp.DEVNULL,
               stdout=stream, check=True, timeout=360)
        stream.seek(0)
        _extract(stream, root)
    rows = _inventory(root)
    after = _inspect(cid)
    post = _stopped(after)
    _need(obs["Image"] == after["Image"] and obs["RestartCount"] == after["RestartCount"]
          and state["StartedAt"] == post["StartedAt"] and state["FinishedAt"] == post["FinishedAt"],
          "Agent restarted during collection")
    snap = dict(_metadata(obs), schema="q14-stopped-snapshot-v1", question=q,
                trial_name=trial.name, native_agent_name="optics40-local", collected_utc=_now(),
                state_after=state, post_collection_agent_state=post,
                artifact_source=source, host_artifact_path=str(root), artifact_entries=rows,
                artifact_tree_sha256=_digest(_canonical(rows)), snapshot_hook_sha256=_hook(),
                inventory_complete=True, truncation=None, submission_protocol_errors=[],
                freeze_semantics="Docker cp between two verified exited states of the same container")
    _write(trial / SNAP, _canonical(snap))
    return snap


def _check(q, trial):
    _need(q in LIVE, "No live receipts expected for this question")
    raw = _proof(trial / SNAP)
    snap = json.loads(raw)
    _need(snap["schema"] == "q14-stopped-snapshot-v1" and snap["question"] == q
          and snap["trial_name"] == trial.name and snap["snapshot_hook_sha256"] == _hook()
          and snap["artifact_source"] == "/app/submission" and snap["inventory_complete"] is True
          and snap["post_collection_agent_state"]["Running"] is False, "Wrong stopped snapshot")
    rows = snap["artifact_entries"]
    _need(snap["artifact_tree_sha256"] == _digest(_canonical(rows)) and
          _inventory(trial / "artifacts/submission") == rows, "Frozen submission has changed")
    docs = {}
    if q in NEED_SNAPSHOT:
        docs[SNAP_KEY] = raw
    if q in SOLVER:
        proof = _proof(trial / TOOLS)
        record = json.loads(proof)
        _need(record["schema"] == "photonics-required-solver-use-v1"
              and isinstance(record["receipts"], list), "Invalid solver record")
        design = record["candidate_sha256"]
        if design:
            hashes = _files(rows)
            _need(design in {pair[1] for pair in hashes.values()} and
                  (q not in NEED_SNAPSHOT or hashes.get("design.json", (0, None))[1] == design),
                  "Recorded candidate differs from frozen submission")
        else:
            _need(not record["receipts"], "Missing candidate digest")
        docs["photonics-required-solver-use.json"] = proof
    else:
        proof = _proof(trial / FINAL)
        record = json.loads(proof)
        _need(record["schema"] == "student-execution-attestation-v1"
              and record["stopped_snapshot_sha256"] == _digest(raw)
              and record["trial_name"] == trial.name, "Invalid project record")
        docs["student-execution-final.json"] = proof
    return snap, raw, docs


def stage(q, trial, proofs_dir):
    """Copy the required receipts. The verifier-start record does not exist yet."""
    trial = _host(trial)
    path = Path(proofs_dir).absolute()
    _host(path.parent)
    _need(not path.is_relative_to(trial / "artifacts"), "Keep proofs outside the submission")
    snap, raw, docs = _check(q, trial)
    path.mkdir(mode=0o700)
    for name, buf in docs.items():
        _write(path / name, buf)
    return path


def begin(q, trial, verifier_image, *, verifier_cid, bundle, source, proofs_dir):
    """Attest the newly created verifier and its staged inputs, before docker start."""
    trial = _host(trial)
    proofs_dir = _host(proofs_dir)
    bundle = _host(bundle)
    snap, raw, docs = _check(q, trial)
    obs = _inspect(verifier_cid)
    _need(obs["Id"] != snap["container_id"] and obs["Image"] == verifier_image
          and obs["State"]["Status"] == "created" and not obs["State"]["Running"]
          and obs["HostConfig"]["ReadonlyRootfs"], "Wrong verifier container")
    mounts = {m["Destination"]: m for m in obs["Mounts"]}
    for dest, local in (("/inputs", bundle), ("/app/submission", source)):
        m = mounts[dest]
        _need(not m["RW"] and m["Type"] == "bind" and Path(m["Source"]) == local,
              "Unexpected verifier input mount")
    for name, data in docs.items():
        _need(_proof(bundle / name) == data == _proof(proofs_dir / name), "Verifier receipt mismatch")
    _need(set(p.name for p in bundle.iterdir()) == set(docs), "Unexpected verifier receipt")
    files = _files(snap["artifact_entries"])
    _need(_files(_inventory(source)) == files, "Verifier answers differ from the stopped container")
    start = dict(_metadata(obs), schema="q14-verifier-start-v1", question=q, trial_name=trial.name,
                 utc=_now(), state=obs["State"], snapshot_sha256=_digest(raw),
                 snapshot_hook_sha256=snap["snapshot_hook_sha256"],
                 prescription_sha256=files.get("design.json", (None, None))[1],
                 verifier_activation="docker create inspected before docker start")
    if q in PROJECT:
        start["student_execution_final_sha256"] = _digest(docs["student-execution-final.json"])
    else:
        start["required_solver_use_sha256"] = _digest(docs["photonics-required-solver-use.json"])
    encoded = _canonical(start)
    _write(trial / START, encoded)
    if q in NEED_SNAPSHOT:
        _write(proofs_dir / START_KEY, encoded)
        _write(bundle / START_KEY, encoded, 0o644)
    return start


def live_verify(args, q, cmd, source, bundle, image, timeout, stdout, stderr):
    """Use a private fresh container. Keep the same computation deadline."""
    _need(cmd[:3] == ["docker", "run", "--rm"], "Unexpected verifier launcher")
    create = ["docker", "create"] + cmd[3:]
    cid = sp.check_output(create, stdin=sp.DEVNULL, text=True, timeout=90).strip()
    _need(HEX.fullmatch(cid), "Docker create returned an invalid ID")
    try:
        begin(q, args.live_trial, image, verifier_cid=cid, bundle=bundle, source=source,
              proofs_dir=args.proofs)
        status = sp.run(["docker", "start", "-a", cid], stdin=sp.DEVNULL, stdout=stdout,
                        stderr=stderr, timeout=timeout).returncode
        obs = _inspect(cid)
        state = _stopped(obs)
        _need(not state["OOMKilled"] and state["ExitCode"] == status, "Verifier failure")
        return status
    finally:
        sp.run(["docker", "rm", "-f", cid], stdin=sp.DEVNULL, capture_output=True, timeout=30, check=True)

