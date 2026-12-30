"""Check file shapes and physical design bounds before submitting a laser circuit."""

import argparse
import json
import math
from pathlib import Path
import tempfile

import numpy as np


ROOT = Path('/app/submission')
BOUNDS = {'width_um': (.48, .54), 'gap_um': (.35, 1.05), 'taper_um': (6., 12.),
          'mirror_field': (.45, .98), 'mirror_phase_rad': (-math.pi, math.pi)}
CASES = ('increase_coarse','increase_fine','decrease_coarse','decrease_fine',
         'matched_increase','matched_decrease')
CHANNELS = ('time_ns','free_ghz','emitted_ghz','laser_power','relative_carrier',
            'return_power','bus_power','drop_power')
THEORY = ('passive_peaks_ghz','passive_widths_ghz','local_transit_ns','initial_branches',
          'frequency_response','noise_frequency_hz','noise_power_transfer')


def file(path, limit):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
        raise ValueError(f'Expected an ordinary file inside the size limit at {path}')
    return path


def design(path):
    data=json.loads(file(path,32_000).read_bytes())
    if not isinstance(data,dict) or set(data)!=BOUNDS.keys():
        raise ValueError(f'The five required design fields are {list(BOUNDS)}')
    for key,(lo,hi) in BOUNDS.items():
        value=data[key]
        if type(value) not in (float,int) or not math.isfinite(value) or not lo<=value<=hi:
            raise ValueError(f'{key} must be a finite number in [{lo}, {hi}]')
    if data['mirror_phase_rad']==math.pi:
        raise ValueError('Specify phases in [-π, π), so use −π for +π')
    return data


def checked_case(parent, label):
    path=parent/'dynamic'/f'{label}.npz'
    with np.load(file(path,36_000_000),allow_pickle=False) as artifact:
        samples=np.asarray(artifact['values'])
        names=tuple(artifact['channels'].tolist())
    if names!=CHANNELS or samples.ndim!=2 or samples.shape[1]!=len(CHANNELS):
        raise ValueError(f'Unexpected channel definitions in {path.name}')
    step=np.diff(samples[:,0])
    if (not 1001<=len(samples)<=350_000 or not np.isrealobj(samples) or not np.isfinite(samples).all()
            or (step<.00495).any() or (step>.00505).any() or samples[0,0]>.002 or samples[-1,0]<1260.87):
        raise ValueError(f'{path.name} does not cover the complete original sweep with finite monotonic time samples')


def write_case(root,label,values):
    if label not in CASES:
        raise ValueError('Use one of the six declared trajectory names')
    root=Path(root)
    area=root/'dynamic'
    area.mkdir(parents=True,exist_ok=True)
    if area.is_symlink():
        raise ValueError('Use an ordinary dynamic/ directory')
    with tempfile.TemporaryDirectory(dir=area,prefix='case-') as temporary:
        candidate=Path(temporary)
        (candidate/'dynamic').mkdir()
        file=candidate/'dynamic'/f'{label}.npz'
        np.savez_compressed(file,channels=np.array(CHANNELS),values=values)
        checked_case(candidate,label)
        file.replace(area/file.name)


def check(root):
    theory=json.loads(file(root/'theory.json',1_500_000).read_bytes())
    if not isinstance(theory,dict) or any(theory.get(key) is None for key in THEORY):
        raise ValueError(f'Theory requires populated quantities {THEORY}')
    for track in CASES:
        checked_case(root,track)
    file(root/'meep'/'metadata.json',1_500_000)
    file(root/'meep'/'complex_ports.npz',28_000_000)
    source=root/'source'
    if source.is_symlink() or not source.is_dir() or not any(
            item.suffix in ('.py','.c','.cpp','.jl') and item.is_file() and not item.is_symlink()
            for item in source.iterdir()):
        raise ValueError('Save runnable theory and analysis under source/')
    file(root/'report.md',1_500_000)


def scaffold(root):
    for name in ('source','meep','dynamic'):
        (root/name).mkdir(mode=0o755,parents=True,exist_ok=True)
    for leaf,template in (('design.json',dict.fromkeys(BOUNDS)),('theory.json',dict.fromkeys(THEORY))):
        path=root/leaf
        if not path.exists():
            with path.open('x',encoding='utf-8') as stream:
                json.dump(template,stream,indent=2)
                stream.write('\n')


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--root',type=Path,default=ROOT)
    group=cli.add_mutually_exclusive_group()
    group.add_argument('--init',action='store_true')
    group.add_argument('--design-only',action='store_true')
    group.add_argument('--case',choices=CASES)
    args=cli.parse_args()
    if args.init:
        scaffold(args.root)
        print('Created missing templates and output directories. Replace nulls before recording numerical results.')
        return
    design(args.root/'design.json')
    if args.case:
        checked_case(args.root,args.case)
    elif not args.design_only:
        check(args.root)
    print('Present and structurally valid for the selected check.')


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,KeyError) as error:
        raise SystemExit(str(error))
