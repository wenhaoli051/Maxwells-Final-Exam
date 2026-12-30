"""Reuse the fringe verifier isolation for one fresh RP01 CLI instance.

This scaffold still requires native Linux/Harbor qualification. Windows author
checks do not exercise chroot, seccomp, mapped identities or artifact transfer.
"""
from contextlib import contextmanager
import ctypes
import errno
import json
import math
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile

from isolation_helpers import (
    SubmittedFileError as SubmissionError,
    _assert_loopback_namespace,
    _kill_group,
    mapped_identity,
    read_regular,
)

JAIL = Path("/opt/replay-root")
WORK = JAIL / "work"
MAX_SOURCE = 4 * 1024 * 1024
MAX_REPLY = 2 * 1024 * 1024
WALL_SECONDS = 120


def deny_cross_process_channels():
    # Each stage has its own unprivileged UID and directory. Also exclude persistent
    # kernel IPC/keyring channels shared by different stages of the same container.
    lib = ctypes.CDLL("libseccomp.so.2")
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    ctx = lib.seccomp_init(0x7FFF0000)  # SCMP_ACT_ALLOW
    if not ctx:
        raise RuntimeError("Cannot initialize restricted syscall filter.")
    names = ("socket socketpair socketcall shmget shmat shmctl shmdt semget semctl semop "
             "semtimedop msgget msgctl msgsnd msgrcv ipc keyctl request_key add_key "
             "io_uring_setup io_uring_enter io_uring_register ptrace process_vm_readv "
             "process_vm_writev pidfd_getfd unshare setns clone clone3 fork vfork "
             "mq_open mq_unlink bpf perf_event_open")
    try:
        for name in names.split():
            number = lib.seccomp_syscall_resolve_name(name.encode("ascii"))
            if number >= 0 and lib.seccomp_rule_add(ctx, 0x00050000 | errno.EPERM, number, 0):
                raise RuntimeError(f"Cannot configure restricted syscall {name}.")
        if lib.seccomp_load(ctx):
            raise RuntimeError("Cannot install restricted syscall filter.")
    finally:
        lib.seccomp_release(ctx)


def verify_environment():
    if (sys.platform != "linux" or os.geteuid() != 0 or
            Path(__file__).resolve().parent != Path("/tests") or not Path("/.dockerenv").is_file()):
        raise RuntimeError("A dedicated Linux verifier container is required.")
    if not Path("/tests/.rp01-verifier").is_file():
        raise RuntimeError("Verifier image marker missing.")
    _assert_loopback_namespace()
    for path in (JAIL, JAIL / "usr", JAIL / "usr/local/bin", WORK):
        st = path.stat(follow_symlinks=False)
        if path.is_symlink() or not path.is_dir() or st.st_uid != 0 or st.st_mode & 0o022:
            raise RuntimeError(f"Trusted root is not protected: {path}")
    entries = Path("/proc/self/mountinfo").read_text().splitlines()
    bounded_work = any(row.split()[4] == str(WORK) and row.split(" - ")[1].startswith("tmpfs ")
                       for row in entries)
    volume = os.statvfs(WORK)
    if not bounded_work or volume.f_blocks * volume.f_frsize > 32 << 20:
        raise RuntimeError("Missing bounded verifier work tmpfs.")


def restricted_child(uid, cwd):
    os.setsid()
    for kind, value in ((resource.RLIMIT_AS, 2 << 30), (resource.RLIMIT_CPU, 120),
                        (resource.RLIMIT_FSIZE, MAX_REPLY), (resource.RLIMIT_NOFILE, 64),
                        (resource.RLIMIT_CORE, 0), (resource.RLIMIT_NPROC, 1)):
        resource.setrlimit(kind, (value, value))
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(38, 1, 0, 0, 0):
        raise OSError(ctypes.get_errno(), "setting no_new_privs failed")
    deny_cross_process_channels()
    os.chroot(JAIL)
    os.chdir(cwd)
    os.setgroups([])
    os.setgid(uid)
    os.setuid(uid)


def load_reply(data):
    def object_pairs(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise SubmissionError("duplicate JSON key")
        return result

    def finite(number):
        value = float(number)
        if not math.isfinite(value):
            raise SubmissionError("non-finite JSON number")
        return value

    def integer(number):
        finite(number)
        return int(number)

    try:
        result = json.loads(data.decode("utf-8"), object_pairs_hook=object_pairs,
                            parse_float=finite, parse_int=integer, parse_constant=finite)
        if not isinstance(result, dict):
            raise SubmissionError("JSON reply must be an object")
        return result
    except (ValueError, UnicodeError, RecursionError, OverflowError) as exc:
        raise SubmissionError("malformed reply: " + str(exc)[:100]) from exc


def invoke(args, uid, cwd, seconds):
    env = {"HOME": cwd, "TMPDIR": cwd, "LANG": "C.UTF-8", "PATH": "/usr/local/bin",
           "LD_LIBRARY_PATH": "/usr/local/lib", "OPENBLAS_NUM_THREADS": "1",
           "MKL_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}
    proc = subprocess.Popen(["/usr/local/bin/python3.12", "-I", "-B", *args],
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            close_fds=True, env=env, preexec_fn=lambda: restricted_child(uid, cwd))
    try:
        return proc.wait(timeout=seconds)
    finally:
        _kill_group(proc)


def one_stage(source, payload):
    uid = mapped_identity()
    root = Path(tempfile.mkdtemp(prefix="stage-", dir=WORK))
    try:
        inner = "/work/" + root.name
        cwd = inner + "/out"
        out = root / "out"
        out.mkdir(mode=0o700)
        os.chown(out, uid, uid)
        (root / "solve.py").write_bytes(source)
        (root / "input.json").write_text(json.dumps(payload, allow_nan=False), encoding="utf-8")
        for name in ("solve.py", "input.json"):
            os.chmod(root / name, 0o444)
        os.chmod(root, 0o711)
        try:
            rc = invoke([inner + "/solve.py", "--input", inner + "/input.json",
                         "--output", cwd + "/output.json"], uid, cwd, WALL_SECONDS)
        except subprocess.TimeoutExpired as exc:
            raise SubmissionError("stage wall time exceeded") from exc
        if rc:
            raise SubmissionError(f"submitted stage exited with status {rc}")
        return load_reply(read_regular(out / "output.json", MAX_REPLY, expected_uid=uid))
    finally:
        shutil.rmtree(root)


@contextmanager
def session(script):
    verify_environment()
    # This check classifies broken numerical-library images and privilege setup separately
    # from a submitted program failure, even if the submission itself is absent.
    uid = mapped_identity()
    probe = ("import os,pathlib,numpy,scipy.linalg; "
             f"assert os.geteuid()=={uid} and os.getegid()=={uid} and os.getgroups()==[]; "
             "assert not any(pathlib.Path(p).exists() for p in "
             "('/tests','/app','/solution','/logs','/proc','/sys','/dev')); "
             "assert not os.access('/work',os.W_OK); assert scipy.linalg.norm([3,4])==5; "
             "from scipy.optimize import linprog; "
             "assert linprog([1.,2.], A_eq=[[1.,1.]], b_eq=[1.], "
             "bounds=[(0.,None),(0.,None)], method='highs', options={'threads':1}).success")
    try:
        if invoke(["-c", probe], uid, "/work", 15):
            raise RuntimeError("Isolated interpreter and filesystem self-check failed.")
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Isolated interpreter self-check timed out.") from exc
    if Path(script) != Path("/app/output/solve.py"):
        raise RuntimeError("Unexpected submission path.")
    source = read_regular(script, MAX_SOURCE)
    yield lambda payload: one_stage(source, payload)
