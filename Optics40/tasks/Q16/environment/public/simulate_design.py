"""Bind actual S4 calls for the final main cell and symmetry-control cell."""

import hashlib
import json
import os
from pathlib import Path
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from raw_s4 import simulate, validate


def read_design():
    descriptor = os.open('/app/submission/design.json', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as file:
        info = os.fstat(file.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= 100 * 1024:
            raise ValueError('Expected a regular design.json of at most 100 KiB')
        raw = file.read(100 * 1024 + 1)
        if len(raw) != info.st_size:
            raise ValueError('Design size changed during read')
    candidate = json.loads(raw)
    if candidate['schema'] != 'q16_complementary_v1':
        raise ValueError('Unexpected polarimeter schema')
    for name in ('geometry', 'control_geometry'):
        validate(candidate[name])
    return raw, candidate


def main():
    try:
        raw, candidate = read_design()
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        print('Submit a bounded and geometrically valid design.json.', file=sys.stderr)
        return 3
    records = []
    for name in ('geometry', 'control_geometry'):
        run = simulate(candidate[name], .808, 0., 121, ('H', 'V', 'D', 'A', 'R', 'L'))
        if run['actual_harmonics'] != 121:
            raise RuntimeError('Unexpected Fourier harmonics count')
        records.append({key:run[key] for key in ('actual_harmonics','states','orders','transmitted_power_raw',
                       'incident_forward_and_backward_power_raw','elapsed_s')})
    print(json.dumps({'schema':'q16_complementary_s4_receipt_r1','solver':'S4',
                      'solver_version':'7fd00a231610bff51f5c7de5f723e3956eab7453',
                      'candidate_sha256':hashlib.sha256(raw).hexdigest(),
                      'main':records[0], 'control':records[1]}, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
