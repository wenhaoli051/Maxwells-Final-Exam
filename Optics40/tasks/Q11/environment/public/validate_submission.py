"""Check the public metagrating geometry and numerical submission contract."""

import argparse
import json
from pathlib import Path
import stat
import sys

import numpy as np


class InvalidSubmission(ValueError):
    pass


def pairs_unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise InvalidSubmission('Duplicate JSON field')
    return result


def validate(path, spec):
    if not stat.S_ISREG(path.lstat().st_mode) or not 0 < path.stat().st_size <= 32768:
        raise InvalidSubmission('design.json must be a regular JSON file of at most 32 KiB')
    raw = path.read_bytes()
    if len(raw) > 32768:
        raise InvalidSubmission('design.json grew while read')
    data = json.loads(raw, object_pairs_hook=pairs_unique)
    if not isinstance(data, dict) or set(data) != {'schema', 'ridges', 'current_audit'} or data.get('schema') != 'q11_current_design_v1':
        raise InvalidSubmission('Expected the declared Q11 schema and three exact keys')
    if not isinstance(data['ridges'], list) or len(data['ridges']) != 4:
        raise InvalidSubmission('Expected four sorted ridges')
    limits = spec['ridges']
    for row, anchor in zip(data['ridges'], limits['center_nominals'], strict=True):
        if not isinstance(row, dict) or set(row) != {'center', 'width'}:
            raise InvalidSubmission('Each ridge requires exactly center and width')
        center, width = row['center'], row['width']
        if type(center) not in (float, int) or type(width) not in (float, int):
            raise InvalidSubmission('Ridge location and width must be numeric')
        if not abs(center-anchor) <= limits['center_max_delta'] or not limits['width_bounds'][0] <= width <= limits['width_bounds'][1]:
            raise InvalidSubmission('Ridge outside its public geometry bounds')
    centers = np.asarray([row['center'] for row in data['ridges']])
    widths = np.asarray([row['width'] for row in data['ridges']])
    gaps = np.diff(np.r_[centers, centers[0]+spec['period']]) - .5*(widths + np.roll(widths, -1))
    if min(gaps) + 1e-10 < limits['minimum_air_gap']:
        raise InvalidSubmission('Insufficient separation at an interior edge or periodic seam')

    audit = data['current_audit']
    shapes = {'background': (7,2), 'current_radiation': (4,7,2), 'mean_currents': (4,7,2),
              'near_field': (7,2), 'ridge_real_work': (4,), 'prop_only_error': ()}
    if not isinstance(audit, dict) or set(audit) != set(shapes):
        raise InvalidSubmission('Missing current audit fields')
    for key, shape in shapes.items():
        supplied = np.asarray(audit[key], dtype=object)
        if supplied.shape != shape or any(type(x) not in (int,float) for x in supplied.flat):
            raise InvalidSubmission(f'Wrong dimensions or type: {key}')
        values = supplied.astype(float)
        if not np.isfinite(values).all() or np.max(abs(values)) > 1e5:
            raise InvalidSubmission(f'Invalid physical data values: {key}')
    return data, raw


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    args = parser.parse_args()
    try:
        validate(args.path, json.loads(Path(__file__).with_name('spec.json').read_bytes()))
    except (OSError, ValueError, OverflowError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(3)
    print('design.json meets the Q11 geometry and numeric format contract')
