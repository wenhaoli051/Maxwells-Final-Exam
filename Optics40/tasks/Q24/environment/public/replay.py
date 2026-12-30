"""Exact absolute driven FEM sweep of the candidate, using the public pole-width samples."""

import hashlib
import json
from pathlib import Path
import sys

import ngsolve as ng

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contract import parse
from model_io import grid, model_contract, regular
from ngsolve_forward import Maxwell


def modal_replay(layers, drive, poles):
    offsets = model_contract()["sample_offsets_in_pump_hwhm"]
    mesh = Maxwell(layers, h=.039)
    trace = []
    for frequency in grid(drive, poles[0], offsets):
        pump, _ = mesh.linear(frequency, "left")
        _, response = mesh.harmonic(frequency, pump, [1] * len(mesh.active))
        trace.append({"frequency": frequency, "fem_right": response["right"], "right_flux": response["right_flux"]})
    return trace, mesh.space.ndof


def main():
    if len(sys.argv) != 1:
        raise ValueError("This protected solver takes no arguments")
    path = Path('/app/submission/design.json')
    try:
        raw = regular(path, 65536)
        layers, drive, poles, _, _, _ = parse(raw)
        if any(not -.07 < pole.imag < -1e-5 for pole in poles):
            raise ValueError("A candidate requires two finite outgoing pole linewidths")
    except (OSError, TypeError, ValueError, KeyError) as error:
        print(str(error), file=sys.stderr)
        return 42
    trace, dofs = modal_replay(layers, drive, poles)
    if regular(path, 65536) != raw:
        raise RuntimeError("The candidate changed during the solver call")
    print(json.dumps({"schema": "q24_two_pole_ngsolve_replay_v1", "solver": "NGSolve",
                      "solver_version": str(ng.__version__), "candidate_sha256": hashlib.sha256(raw).hexdigest(),
                      "model_contract_sha256": hashlib.sha256(Path(__file__).with_name('model_contract.json').read_bytes()).hexdigest(),
                      "sweep": trace, "dofs": dofs}, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
