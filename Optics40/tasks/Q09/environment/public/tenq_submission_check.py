"""Small public file checker and checkpoint helper for the common Harbor agent."""
import argparse
import hashlib
import json
from pathlib import Path
import re


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("init", "check", "save"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--name")
    parser.add_argument("--include", action="append", default=[])
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    if args.operation == "init":
        return
    names = {"submission.json", "report.md", *args.include}
    contents = {}
    for name in sorted(names):
        path = root / name
        if (not path.is_symlink() and path.is_file() and path.resolve() == path and path.is_relative_to(root)
                and 0 < path.stat().st_size <= 2 * 1024**2):
            contents[name] = path.read_bytes()
    submission = "submission.json" in contents
    if submission:
        try:
            submission = isinstance(json.loads(contents["submission.json"]), dict)
        except (ValueError, UnicodeError):
            submission = False
    result = {"status": "ready_for_review" if submission and "report.md" in contents else "partial",
              "referenced_files": list(contents), "scientific_verification": "not_performed"}
    if args.operation == "save":
        if not args.name or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", args.name):
            raise ValueError("invalid checkpoint name")
        folder = root / "checkpoints" / args.name
        if folder.resolve().parent != root / "checkpoints":
            raise ValueError("unexpected checkpoint path")
        folder.mkdir(parents=True, exist_ok=False)
        copies = folder / "snapshot"
        copies.mkdir()
        manifest = {}
        for name, raw in contents.items():
            destination = copies / name
            destination.parent.mkdir(exist_ok=True, parents=True)
            destination.write_bytes(raw)
            manifest[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf8")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
