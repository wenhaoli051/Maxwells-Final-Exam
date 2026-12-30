"""Check the file interface without evaluating the held-out optical link."""
import json
from pathlib import Path
import sys
import zipfile

import numpy as np


KEYS = {'lambda_guess', 'continuous_template', 'discrete_scale', 'calibration_lambda', 'calibration_b'}


def input_files(root):
    for name, bound in {'design.json': 16000, 'tx.npz': 850000, 'receiver.py': 160000, 'report.md': 160000}.items():
        path = root / name
        if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= bound:
            raise ValueError(f'Missing or invalid regular file {name}')
    design = json.loads((root / 'design.json').read_bytes())
    if set(design) != KEYS:
        raise ValueError('design.json keys differ from the contract')
    for name in KEYS:
        vals = np.asarray(design[name], dtype=float)
        if vals.shape != ((25, 2) if name == 'continuous_template' else (2,)) or not np.isfinite(vals).all():
            raise ValueError(f'Wrong shape or nonfinite numbers in {name}')
    with zipfile.ZipFile(root / 'tx.npz') as z:
        if z.namelist() != ['waveforms.npy'] or z.infolist()[0].file_size > 420000:
            raise ValueError('Expected one bounded waveform member')
    with np.load(root / 'tx.npz', allow_pickle=False) as z:
        q = z['waveforms']
    if q.shape != (16, 1536) or q.dtype.kind != 'c' or not np.isfinite(q).all():
        raise ValueError('Expected finite complex array waveforms with shape (16, 1536)')
    return design, q


if __name__ == '__main__':
    input_files(Path(sys.argv[1] if len(sys.argv) > 1 else '/app/submission'))
    print('All required files and interfaces are present.')
