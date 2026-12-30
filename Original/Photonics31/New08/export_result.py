"""Inside the candidate-only container. Export bounded results without host write mounts."""

import os
from pathlib import Path
import stat
import subprocess
import sys


DEST=Path("/tmp/result.npz")
MAX_RESULT=480_000


def run():
    if DEST.exists():
        raise RuntimeError("unexpected existing scratch result")
    command=["/opt/em-suite/bin/em-fem-python","-B","/candidate/recover.py",
             "--input","/data/observation.npz","--plan","/candidate/design.json","--output",str(DEST)]
    code=subprocess.run(command,cwd="/candidate",stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                        timeout=50,check=False).returncode
    if code:
        return 42
    with os.fdopen(os.open(DEST,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),"rb") as handle:
        st=os.fstat(handle.fileno())
        if not stat.S_ISREG(st.st_mode) or not 1<=st.st_size<=MAX_RESULT:
            return 42
        raw=handle.read(MAX_RESULT+1)
    if not 1<=len(raw)<=MAX_RESULT:
        return 42
    sys.stdout.buffer.write(raw)
    return 0


if __name__=="__main__":
    try:
        raise SystemExit(run())
    except (OSError,subprocess.TimeoutExpired,ValueError):
        raise SystemExit(42)
