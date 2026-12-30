"""Public packaging helper only: hashes the student's files, never builds/solves physics."""
import argparse
import hashlib
import json
import re
from pathlib import Path, PurePosixPath


def data_file(root, name):
    q = PurePosixPath(name)
    if (not name or "\\" in name or "\x00" in name or q.is_absolute() or str(q) != name or
            any(x in (".", "..") or not re.fullmatch(r"[A-Za-z0-9_.-]{1,120}", x) for x in q.parts)):
        raise ValueError("Use a canonical relative source path")
    p = root
    for part in q.parts:
        p = p / part
        if p.is_symlink():
            raise ValueError("Linked source paths are unsupported")
    if p.is_symlink() or not p.is_file() or p.stat().st_nlink != 1:
        raise ValueError("Use an ordinary saved file")
    p.resolve(strict=True).relative_to(root)
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path.cwd())
    p.add_argument("--source", action="append", required=True)
    p.add_argument("--geometry", required=True)
    p.add_argument("--output", type=Path, default=Path("execution_request.json"))
    p.add_argument("argv", nargs=argparse.REMAINDER)
    a = p.parse_args()
    root = a.root.resolve(strict=True)
    argv = a.argv[1:] if a.argv[:1] == ["--"] else a.argv
    request = {"source_files": {n: data_file(root, n) for n in a.source},
               "geometry": {"path": a.geometry, "sha256": data_file(root, a.geometry)},
               "argv": argv}
    target = a.output if a.output.is_absolute() else root / a.output
    target.resolve().relative_to(root)
    temporary = target.with_name(target.name + ".pending")
    temporary.write_text(json.dumps(request, indent=2) + "\n", encoding="utf-8")
    temporary.replace(target)
    print("Saved execution_request.json; this helper does not certify software use.")


if __name__ == "__main__":
    main()
