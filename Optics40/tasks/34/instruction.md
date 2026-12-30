# Task 34 · Use one optical probe to switch a microlaser

The active medium can retain different spatial carrier distributions after preparations with indistinguishable early modal power. Use one calibrated local depletion pulse to learn the hidden state, then design a fixed-budget pump waveform that switches a fresh repeat of the preparation into the designated mode. Also forecast the response when a different prescribed depletion pulse precedes the selected waveform.

Submit a standalone `/app/output/solve.py` accepting `--input FILE --output FILE`. It runs first for probe design and again in a fresh process for reconstruction and control. The apparatus, data layouts and scoring are in `/app/input/SPEC.md`. The verifier executes the program on unseen preparation and apparatus instances.

## Source and JSON size limits

Submit `solve.py` as one ordinary, single-link regular file, not a symbolic link. Its maximum size is 4 MiB (4,194,304 bytes), including any embedded lookup data. Each emitted JSON reply remains limited to 2 MiB (2,097,152 bytes). All other stated execution and physical limits remain unchanged.

Each isolated replay stage has a wall-time limit of 120 seconds, a CPU-time limit of 120 seconds, and a 2 GiB (2,147,483,648-byte) virtual-address-space limit. These are verification-stage budgets, separate from the original development allowance.

## Isolated optimizer compatibility

The final isolated replay permits one process and one computational thread. Its pinned SciPy 1.12.0 HiGHS `linprog` backend runs serially by default; `options={"threads": 0}` and `options={"threads": 1}` also select that one serial worker. Other thread counts are rejected. This numerical-library compatibility setting does not change the optical equations, tolerances, wall/CPU limits or memory budget.
