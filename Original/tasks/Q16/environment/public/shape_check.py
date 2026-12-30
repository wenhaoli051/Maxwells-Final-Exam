"""Check public file/schema/array admission limits; never run S4 or score physics."""

import json
import re
from pathlib import Path

import numpy as np

from raw_s4 import validate


ARRAY_SPECS = {'matrices': ((3,2,5,4),1.01), 'decoders': ((3,6,4,5),350),
               'control_matrix': ((5,4),1.01), 'control_pair': ((2,4),1.01),
               'mirror_matrix': ((5,4),1.01), 'circular_information': ((3,6),1.01),
               'pillar_e2': ((3,2,2),2000), 'decoder_slopes': ((3,6,4,5),1e7),
               'calibration_states': ((3,4),1.01), 'matrix_slopes': ((3,5,4),1e3),
               'dc_reference': ((3,5),1.01), 'complementary_contrast': ((3,5,3),2.),
               'normalized_reconstructor': ((3,6,3,5),500.)}
SHAPES = {key:spec[0] for key,spec in ARRAY_SPECS.items()}
CAP = 100 * 1024
REPORT_HEADINGS = {'## Complementary and absolute Stokes calibration',
                   '## Etch and detector controls', '## Origin of the diffraction patterns'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_submission(work):
    """Validate data-only public prerequisites, without scientific simulation."""
    work = Path(work)
    path = work/'design.json'
    require(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= CAP,
            'Expected a regular design.json of 1 to 102400 bytes')
    raw = path.read_bytes()
    require(0 < len(raw) <= CAP, 'design.json exceeds the size limit')
    d = json.loads(raw)
    require(isinstance(d,dict) and d.get('schema') == 'q16_complementary_v1', 'Wrong schema')
    require(set(d) == set(SHAPES) | {'schema', 'geometry', 'control_geometry'}, 'Wrong keys')
    design, control = validate(d['geometry']), validate(d['control_geometry'])
    require(abs(control[7]) <= 1e-12 and all(abs(x/90-round(x/90)) <= 1e-12 for x in (control[2],control[5])), 'Mirror geometry')
    require(np.max(np.abs(np.asarray(control[-2:])-design[-2:])) <= 1e-12, 'Keep pitch and height in the control')
    for key, (shape, limit) in ARRAY_SPECS.items():
        a = np.asarray(d[key])
        require(a.shape == shape and a.dtype.kind in 'iuf', f'{key}: expected real numeric shape {shape}')
        data = a.astype(float)
        require(np.isfinite(data).all() and np.max(np.abs(data)) <= limit,
                f'{key}: values must be finite and have absolute value <= {limit}')
    require(np.min(d['dc_reference']) > 0, 'The nominal unpolarized powers must be positive')
    for key in ('decoders', 'decoder_slopes', 'normalized_reconstructor'):
        decoder = np.asarray(d[key])
        require(all(np.max(np.abs(decoder[:,i+1,:,i])) <= 1e-12 for i in range(5)), 'Erase the missing detector column')
    states = np.asarray(d['calibration_states'])
    require(np.max(np.abs(states[:,0]-1)) <= 1e-10 and np.max(np.linalg.norm(states[:,1:],axis=1)) <= 1+1e-10, 'Physical reference states')
    report = work/'report.md'
    require(report.is_file() and not report.is_symlink() and 120 <= report.stat().st_size <= 65536,
            'Expected regular report.md of 120 to 65536 bytes')
    require(REPORT_HEADINGS <= set(re.findall(r'^## [^\n]+', report.read_text(encoding='utf-8'),re.MULTILINE)),
            'Missing required scientific report headings')
    return d


def main():
    check_submission(Path('/app/submission'))
    print('Public file, schema and array limits are valid; this is not a scientific score. Run the prescribed S4 simulate tool on the final file.')


if __name__ == '__main__':
    main()
