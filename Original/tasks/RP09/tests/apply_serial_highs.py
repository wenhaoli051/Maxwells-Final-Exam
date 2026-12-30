import ast
from hashlib import sha256
import importlib.util
import os
from pathlib import Path

import numpy
import scipy

EXPECTED_LINUX_SOURCE = '41bac9c246bf2b3df16e9399ca641c9bb36d7979b34fdcb10ac91e7eb64d2f9f'


def patch(source):
    """Render the three scoped edits in memory to the earlier pinned SciPy version."""
    pairs=(
        (b'                   mip_max_nodes=None,\n                   **unknown_options):',
         b'                   mip_max_nodes=None,\n                   threads=1,\n                   **unknown_options):'),
        (b'    if unknown_options:\n',
         b'    if (isinstance(threads, (bool, np.bool_)) or not isinstance(threads, (int, np.integer))\n'
         b'            or threads not in (0, 1)):\n'
         b'        raise ValueError("HiGHS linprog supports one replay worker; use threads=0 or threads=1.")\n'
         b'    if unknown_options:\n'),
        (b"        'presolve': presolve,\n",b"        'presolve': presolve,\n        'threads': 1,\n"),
    )
    if b'\r\n' in source:
        if source.count(b'\r\n')!=source.count(b'\n'):
            raise ValueError('Pinned SciPy source has inconsistent line endings.')
        pairs=tuple((old.replace(b'\n',b'\r\n'),new.replace(b'\n',b'\r\n')) for old,new in pairs)
    result=source
    for old,new in pairs:
        if result.count(old)!=1:
            raise ValueError('Pinned SciPy source anchor is ambiguous.')
        result=result.replace(old,new)
    base=ast.parse(source)
    revised=ast.parse(result)
    structure=lambda n: [ast.dump(x) for x in n.body if not isinstance(x,ast.FunctionDef) or x.name!='_linprog_highs']
    assert structure(base)==structure(revised)
    restore=result
    for old,new in reversed(pairs):
        restore=restore.replace(new,old)
    assert restore==source
    return result


def main():
    if scipy.__version__ != "1.12.0" or numpy.__version__ != "1.26.4":
        raise ValueError("The pinned scientific base libraries differ")
    spec = importlib.util.find_spec("scipy.optimize._linprog_highs")
    origin = Path(spec.origin)
    root = Path("/opt/replay-root")
    if (not origin.is_relative_to("/usr/local/lib") or origin.resolve() != origin
            or root.resolve() != root or origin.name != "_linprog_highs.py"):
        raise ValueError("The pinned SciPy source is outside the verified build root")
    target = root / origin.relative_to("/")
    if target.resolve() != target or not target.is_file():
        raise ValueError("The protected verifier copy is missing")
    upstream = origin.read_bytes()
    before = sha256(upstream).hexdigest()
    if EXPECTED_LINUX_SOURCE is not None and before != EXPECTED_LINUX_SOURCE:
        raise ValueError("The pinned Linux SciPy module hash differs")
    if target.read_bytes() != upstream:
        raise ValueError("The protected verifier copy differs from the base module")
    rendered = patch(upstream)
    mode = target.stat().st_mode & 0o777
    swap = target.with_name("_linprog_highs.py.rp09-new")
    with swap.open("xb") as stream:
        stream.write(rendered)
    swap.chmod(mode)
    os.replace(swap, target)
    for cached in (target.parent / "__pycache__").glob("_linprog_highs.*.pyc"):
        cached.unlink()
    if origin.read_bytes() != upstream or target.read_bytes() != rendered:
        raise ValueError("The isolated verifier module update did not apply exactly")
    print("RP09 validator SciPy source_sha256=" + before + " isolated_sha256=" + sha256(rendered).hexdigest())


if __name__ == "__main__":
    main()
