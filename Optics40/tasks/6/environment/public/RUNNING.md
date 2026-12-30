# Task 6 · Files, software and checkpoints

Public files are in `/app/q01/public`. Save your work in `/app/submission`. The `q01-python` command starts Python in the pinned software environment. It provides no task-specific API for unit cells, meshes, Bloch eigenproblems or topology. Write your own programs using the installed libraries.

## Complete geometry

Set `schema_version` in `layout.json` to `q01-explicit-geometry-v3`. Supply `axial_ratio`, `epsilon_r`, `solids` and `voids`. Each `box` has `center_mm` and `size_mm`. Each `cylinder` has `center_mm`, `axis` (`x`, `y` or `z`), `radius_mm` and `length_mm`. The metal is the union of the solids minus the union of the voids. The evaluator neither replicates primitives nor applies symmetry operations to complete the geometry. The schema specifies the format only and supplies no working design.

## Format checks and checkpoints

```bash
cd /app/submission
q01-python -B /app/q01/public/format.py init --root /app/submission
q01-python -B /app/q01/public/format.py check --root /app/submission
q01-python -B /app/q01/public/format.py save --root /app/submission --name checkpoint_01
```

The utility checks JSON and file references and saves existing files with their SHA hashes. It does not construct geometry, certify CAD or symmetry, generate meshes, solve the equations, compute topological quantities or decide scientific validity. A status of `partial` means the work is incomplete. A status of `invalid` indicates a format problem. A status of `ready_for_review` means only that the files are ready. Give each checkpoint a new name. Save results to files so that transient terminal output is never the only record. Final grading starts from `/app/submission/submission.json`.

Submit the programs, commands, inputs and available outputs from the actual runs. The evaluator independently checks software execution and cannot rely solely on logs or receipts you write yourself.

## Trusted execution of your programs

Follow `EXECUTION.md` to register your source files and complete layout with the general packaging tool. Then invoke the registered `student_execution.run_student_code` tool. This interface runs the registered program and records its provenance. It supplies no unit-cell, Bloch, PDE or Berry algorithms and does not certify scientific success.
