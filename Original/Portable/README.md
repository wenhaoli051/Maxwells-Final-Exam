# Local replay of 25 specialized tasks

Use Linux x86_64, Python 3.11+ and local Docker. Import the public base environments with the matching R2 offline installer first. This directory uses only the em and lens environments and requires no author solutions. Extract the package in a trusted directory. Choose a new output directory outside the extracted tree. Run untrusted submissions only on an isolated machine.

    python3 -I -B Original/Portable/portable.py 13 --prepare
    python3 -I -B Original/Portable/portable.py 13 --submission /tmp/answer --out /tmp/check-13
    python3 -I -B Original/Portable/portable.py 6 --submission /tmp/answer --proofs /tmp/provenance --out /tmp/check-6

- Tasks 11, 14, 23, 26, 37 and 38 support direct grading. Tasks 13 and 24 rerun frozen programs in independent containers to generate evidence for this local replay.
- The other 17 tasks require receipts saved by the trusted runner during solving. See the `required` and `optional` fields in [tasks.json](../Photonics31/tasks.json). Missing required receipts produce `missing_receipts` and a null score. Task 10 may require manual adjudication of the method. Never trust receipts supplied by a participant.
- `--prepare` prepares local images only. Several tasks can reuse the same image. Task 6 creates a dedicated interpreter entry point, task 10 checks MPI, Meep, NGSolve and JSON Schema, and task 15 uses the lens environment.
- `result.json` records the environment, actual image ID, receipt digests, original program exit status and score. Portable replay always sets `official_image=false`. The original specialized images for tasks 13 and 24 cannot be distributed in this package. In a working copy only, the runner binds the image identity to the actual local image, preserves isolation, input checks and scoring functions, and records the hashes before and after the change. The original `../Photonics31/replay.py` entry point and task files remain unchanged.
