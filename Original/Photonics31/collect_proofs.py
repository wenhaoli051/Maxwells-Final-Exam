"""Collect existing verifier evidence from a trusted, completed Harbor trial.

Run on a local Linux evaluation host with Python 3.12. The trial root must
have been under the operator's exclusive control from the start. This utility
neither produces nor signs evidence. It never executes a submission.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

SOLVER = frozenset("New01 New02 Q11 Q27 Q35 Q14 Q16 New06 Q30 New09 New10 New11 Q33 Q34 Q24".split())
STUDENT = frozenset(("Q01", "New03"))
SNAPSHOT = STUDENT | {"Q24", "New10", "New11"}
TASKS = SOLVER | STUDENT
MAX_JSON = 64 * 1024 * 1024
HOST = {
    "q14-stopped-snapshot.json": "trusted_submission_snapshot.json",
    "q14-verifier-start.json": "trusted_verifier_start.json",
    "photonics-required-solver-use.json": "trusted_required_solver_use.json",
    "student-execution-final.json": "trusted_student_execution_final.json",
}
FORBIDDEN = {"artifacts", "submission", "app", "agent", "verifier", "output"}
HEX = re.compile(r"[0-9a-f]{64}")


class InvalidEvidence(Exception):
    pass


def need(ok, code):
    if not ok:
        raise InvalidEvidence(code)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def strict_object(pairs):
    val = dict(pairs)
    need(len(pairs) == len(val), "duplicate_json_keys")
    return val


def host_dir(path):
    path = path.absolute()
    need(path.resolve(strict=True) == path and path.is_dir(), "linked_or_noncanonical_directory")
    mode = path.stat()
    need(mode.st_uid in (0, os.geteuid()) and not mode.st_mode & 0o022,
         "host_directory_not_private")
    return path


def read_regular(path, *, host):
    # Only fixed host-side filenames are parsed as JSON. Submitted files
    # are read as uninterpreted bytes solely to compare SHA-256 digests.
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "linked_or_nonregular_file")
    if host:
        need(info.st_uid in (0, os.geteuid()) and not info.st_mode & 0o022,
             "unsafe_host_file_permissions")
        need(0 < info.st_size <= MAX_JSON, "invalid_host_file_size")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        first = os.fstat(stream.fileno())
        need(os.path.samestat(first, info) and first.st_nlink == 1, "file_replaced")
        value = stream.read(MAX_JSON + 1) if host else hashlib.file_digest(stream, "sha256").hexdigest()
        last = os.fstat(stream.fileno())
    need((first.st_size, first.st_mtime_ns, first.st_ctime_ns) ==
         (last.st_size, last.st_mtime_ns, last.st_ctime_ns) and
         os.path.samestat(last, path.lstat()), "file_changed_during_check")
    if not host:
        return info.st_size, value
    need(len(value) == info.st_size, "incomplete_host_file")
    data = json.loads(value, object_pairs_hook=strict_object)
    need(isinstance(data, dict), "expected_host_object")
    return value, data


def answer_root(trial):
    # The inventory's host_artifact_path is never dereferenced.
    roots = []
    for rel in ("artifacts/submission", "artifacts/app/submission"):
        folder = trial / rel
        if folder.exists() or folder.is_symlink():
            need(folder.resolve(strict=True) == folder and folder.is_dir(), "invalid_artifact_root")
            roots.append(folder)
    need(len(roots) == 1, "missing_or_ambiguous_submission")
    return roots[0]


def check_inventory(folder, snapshot):
    rows = snapshot["artifact_entries"]
    need(isinstance(rows, list) and snapshot["inventory_complete"] is True, "incomplete_inventory")
    need(digest(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()) ==
         snapshot["artifact_tree_sha256"], "inventory_hash_mismatch")
    expect = {}
    names = set()
    for row in rows:
        name = row["path"]
        need(name and "\\" not in name and not any(x in ("", ".", "..") for x in name.split("/"))
             and name not in names, "bad_inventory_name")
        names.add(name)
        need(row["kind"] in ("file", "directory"), "unsafe_inventory_type")
        if row["kind"] == "file":
            need(row["nlink"] == 1 and HEX.fullmatch(row["sha256"]), "invalid_inventory_entry")
            expect[name] = (row["bytes"], row["sha256"])
    need(expect, "empty_submission_no_proof_export")
    actual = {}
    pending = [folder]
    while pending:
        parent = pending.pop()
        need(parent.resolve(strict=True) == parent, "linked_artifact_parent")
        for child in parent.iterdir():
            name = child.relative_to(folder).as_posix()
            if stat.S_ISDIR(child.lstat().st_mode):
                pending.append(child)
            else:
                need(name in expect, "unexpected_submission_file")
                actual[name] = read_regular(child, host=False)
    need(actual == expect, "submission_differs_from_snapshot")
    return {k: v[1] for k, v in actual.items()}


def check_task(q, trial, payload):
    c = payload["config.json"][1]
    r = payload["result.json"][1]
    snap = payload["trusted_submission_snapshot.json"][1]
    start = payload["trusted_verifier_start.json"][1]
    need(trial.name == c["trial_name"] == r["trial_name"] == snap["trial_name"]
         and bool(r.get("finished_at")), "trial_id_or_completion_mismatch")
    task = r["task_name"].split("/")[-1].lower()
    need(task == q.lower() or task.startswith(q.lower()+"-") or
         (q == "New02" and task == "finite-optical-trefoil"), "wrong_task")
    need(snap["schema"] == "q14-stopped-snapshot-v1" and
         snap["post_collection_agent_state"]["Running"] is False and
         snap["artifact_source"] == "/app/submission", "not_a_stopped_submission")
    sh = digest(payload["trusted_submission_snapshot.json"][0])
    need(start["schema"] == "q14-verifier-start-v1" and
         start["snapshot_sha256"] == sh and
         start["snapshot_hook_sha256"] == snap["snapshot_hook_sha256"], "wrong_start_record")
    folder = answer_root(trial)
    hashes = check_inventory(folder, snap)
    if q in SOLVER:
        solver = payload["trusted_required_solver_use.json"][1]
        need(solver["schema"] == "photonics-required-solver-use-v1" and
             isinstance(solver["receipts"], list), "bad_solver_receipt")
        candidate = solver["candidate_sha256"]
        need((candidate and candidate in hashes.values()) or
             (not candidate and not solver["receipts"]), "solver_binding_mismatch")
        if q in SNAPSHOT and candidate:
            need(hashes.get("design.json") == candidate == start.get("prescription_sha256"),
                 "design_binding_mismatch")
    if q in STUDENT:
        buf, final = payload["trusted_student_execution_final.json"]
        need(final["schema"] == "student-execution-attestation-v1" and
             final["stopped_snapshot_sha256"] == sh and final["trial_name"] == trial.name and
             start["student_execution_final_sha256"] == digest(buf), "execution_chain_mismatch")
    return folder


def collect(q, trial, out):
    need(sys.platform.startswith("linux"), "requires_linux_host")
    need(q in TASKS, "unsupported_task")
    trial = host_dir(trial)
    need(not FORBIDDEN.intersection(trial.parts), "use_a_trusted_trial_root_not_an_answer")
    out = out.absolute()
    host_dir(out.parent)
    need(not FORBIDDEN.intersection(out.parts) and not out.is_relative_to(trial)
         and not out.exists() and not out.is_symlink(), "use_a_new_external_proof_directory")
    required = []
    if q in SOLVER:
        required.append("photonics-required-solver-use.json")
    if q in SNAPSHOT:
        required.extend(("q14-stopped-snapshot.json", "q14-verifier-start.json"))
    if q in STUDENT:
        required.append("student-execution-final.json")
    payload = {}
    names = {"result.json", "config.json", "trusted_submission_snapshot.json",
             "trusted_verifier_start.json"} | {HOST[name] for name in required}
    for name in sorted(names):
        need((trial/name).is_file(), "missing_host_record:" + name)
        payload[name] = read_regular(trial/name, host=True)
    folder = check_task(q, trial, payload)
    # All inputs are now validated. No receipt bytes are generated or edited.
    for name in sorted(names):
        need(payload[name][0] == read_regular(trial/name, host=True)[0], "host_file_changed")
    out.mkdir(mode=0o700)
    checks = {}
    try:
        for target in required:
            buf = payload[HOST[target]][0]
            fd = os.open(out/target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(buf)
            need(read_regular(out/target, host=True)[0] == buf, "proof_copy_mismatch")
            checks[target] = digest(buf)
    except BaseException:
        for target in required:
            (out/target).unlink(missing_ok=True)
        out.rmdir()
        raise
    return dict(status="copied_existing_records", task=q,
                submission_subdir=folder.relative_to(trial).as_posix(),
                files=checks, scientific_score=None)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("task", choices=sorted(TASKS))
    p.add_argument("--trial", type=Path, required=True, help="Trusted completed Harbor trial root")
    p.add_argument("--out", type=Path, required=True, help="New directory outside Harbor trials")
    a = p.parse_args()
    try:
        print(json.dumps(collect(a.task, a.trial, a.out), sort_keys=True))
    except (InvalidEvidence, ValueError, OSError, KeyError, TypeError, AttributeError, RecursionError) as e:
        print(json.dumps(dict(status="proofs_unavailable", scientific_score=None,
                              reason=str(e) if isinstance(e, InvalidEvidence) else type(e).__name__)))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

