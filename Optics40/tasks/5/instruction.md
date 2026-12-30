# Task 5 · Choose a weak material-sensitive measurement and a safe nonlinear optical pump

You operate a calibrated three-mode optical device containing a useful absorbing
material and metal. Its internal material participation is unknown. You receive
the optical calibration and cold reflected/transmitted power measurements.
Choose one additional biased coherent measurement,then design a finite optical
pulse that loads useful energy at a prescribed time while limiting all metal-associated absorption caused by that pulse and its subsequent ring-down. The strong-pump propagation includes the known passive cubic response eta=.20,chi=1.00;the supplementary probe measures its zero-intensity linearization.

The full nonlinear scientific model,units,measurement uncertainties,control family and acceptance
rules are in `/app/input/SPEC.md`. The only unknown material object is a real
symmetric matrix with the disclosed continuous orthogonal-orbit family. No list
of candidate devices or mechanism labels is supplied. Any successful method is
allowed;you are not required to return a parameter estimate or an explanation.

Write one self-contained Python program at `/app/output/solve.py`. It is called
with `python solve.py --input REQUEST.json --output RESPONSE.json`. Each call
runs in a fresh isolated process. The request contains `stage`,either `choose`
or `pump`. The pump request repeats the complete public calibration,initial data,
locked probe setting and measured complex fields. Do not depend on files or state
created by an earlier call.

For `choose`,return a `probe` object with `delta_over_kappa0` and
`frequency_offset_over_kappa0`. For `pump`,return a `coefficients` object with
six `real` and six `imag` values. Complete format-only examples,JSON schemas and
an optional neutral JSON helper are supplied. Additional diagnostic fields are
ignored;they do not affect the score. No task-specific simulator,inverse method,
reference solution,hidden-device values or field/Gramian cache is supplied.

Solve limit: 3 hours, 8 CPUs, 16 GiB RAM, 0 GPUs. Each isolated stage has120seconds
wall and CPU time and2GiB address space. Source must be one ordinary single-link
Python file of at most256KiB. General Python,NumPy and SciPy are permitted in both
development and replay. The checker executes your actual program for each hidden
device and independently checks the returned pulse. All devices must pass.
