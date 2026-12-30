"""Unmodified primitives from the reviewed science-pair/v2 verifier runner."""
import errno
import os
from pathlib import Path
import secrets
import signal
import stat
import subprocess


class RuntimeConfigurationError(RuntimeError):
    """An environment/verifier failure; never convert to an agent score zero."""

class SubmittedFileError(ValueError):
    """An invalid submitted regular file or output artifact."""

def read_regular(path,limit,expected_uid=None):
    """Read one inode without following links or blocking on FIFOs/devices."""
    path=Path(path)
    flags=os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_NONBLOCK
    try:
        fd=os.open(path,flags)
    except OSError as exc:
        raise SubmittedFileError('regular_file_unreadable_or_link: '+path.name) from exc
    try:
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1:
            raise SubmittedFileError('regular_single_link_file_required: '+path.name)
        if expected_uid is not None and before.st_uid!=expected_uid:
            raise SubmittedFileError('file_owner_mismatch: '+path.name)
        if before.st_size>limit:raise SubmittedFileError('file_size_limit: '+path.name)
        chunks=[];count=0
        while count<=limit:
            chunk=os.read(fd,min(65536,limit+1-count))
            if not chunk:break
            chunks.append(chunk);count+=len(chunk)
        after=os.fstat(fd)
        if count>limit or count!=before.st_size or before.st_size!=after.st_size or before.st_mtime_ns!=after.st_mtime_ns or before.st_ino!=after.st_ino:
            raise SubmittedFileError('file_changed_or_oversized: '+path.name)
        return b''.join(chunks)
    finally:os.close(fd)

def _assert_loopback_namespace():
    # /sys/class/net can also contain control entries such as bonding_masters.
    # These two kernel interfaces describe this process's network namespace.
    import socket
    try:
        named={name for _,name in socket.if_nameindex()}
        text=Path('/proc/self/net/dev').read_text(encoding='ascii')
        proc={line.rsplit(':',1)[0].strip() for line in text.splitlines() if ':' in line}
    except (OSError,ValueError,UnicodeError) as exc:
        raise RuntimeConfigurationError('Cannot inspect current network namespace.') from exc
    if named!={'lo'} or proc!={'lo'}:
        raise RuntimeConfigurationError('Verifier must have Docker network_mode none (loopback only).')
    return {'socket_interfaces':sorted(named),'proc_interfaces':sorted(proc)}

def mapped_identity():
    ur=[tuple(map(int,line.split())) for line in Path('/proc/self/uid_map').read_text().splitlines()]
    gr=[tuple(map(int,line.split())) for line in Path('/proc/self/gid_map').read_text().splitlines()]
    for u,_,uc in ur:
        for g,_,gc in gr:
            lo=max(u,g,10000);hi=min(u+uc,g+gc,1000000000)
            if hi>lo:return lo+secrets.randbelow(hi-lo)
    raise RuntimeConfigurationError('No mapped unprivileged UID/GID available.')

def _kill_group(proc):
    try:os.killpg(proc.pid,signal.SIGKILL)
    except ProcessLookupError:pass
    except OSError as exc:
        if exc.errno!=errno.ESRCH:raise RuntimeConfigurationError('Cannot terminate submitted process group.') from exc
    try:proc.wait(timeout=10)
    except subprocess.TimeoutExpired as exc:raise RuntimeConfigurationError('Submitted process cleanup failed.') from exc
