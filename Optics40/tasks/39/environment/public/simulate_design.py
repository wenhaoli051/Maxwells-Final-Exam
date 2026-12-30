"""Produce a receipt for the protected run of the submitted full-wave device."""

import hashlib
import json
from pathlib import Path
import sys

import ngsolve as ng

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contract import parse
from ngsolve_forward import basic

path = Path('/app/submission/design.json')
raw = path.read_bytes()
layers, frequency, _, signs, _, _ = parse(raw)
data = basic(layers, frequency, signs)
data.update(schema='q24_aperiodic_ngsolve_receipt_v2', solver='NGSolve', solver_version=str(ng.__version__),
            candidate_sha256=hashlib.sha256(raw).hexdigest(), frequency=frequency)
print(json.dumps(data, allow_nan=False))
