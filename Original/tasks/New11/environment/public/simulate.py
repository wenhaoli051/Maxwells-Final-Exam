"""Registered Meep cold-structure measurement for a submitted layered open cavity."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time

import numpy as np
import meep as mp

sys.path.insert(0,str(Path(__file__).resolve().parent))
from cold_measure import LAYERS, MONITORS_UM, PROBE_UM, RES, measure, normalize


ROOT = Path('/app/submission')
SCHEMA = 'new11-meep-cold-cavity-v1'


def proposed_index(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>8192:
        raise ValueError('Save one regular small design.json')
    def unique(pairs):
        values = dict(pairs)
        if len(values)!=len(pairs):
            raise ValueError('Duplicate JSON names')
        return values
    raw = path.read_bytes()
    parsed = json.loads(raw,object_pairs_hook=unique)
    if not isinstance(parsed,dict) or set(parsed)!={'refractive_index'}:
        raise ValueError('Expected exactly the refractive_index array')
    profile = parsed['refractive_index']
    if (not isinstance(profile,list) or len(profile)!=LAYERS
            or not all(type(value) in (int,float) and 2.45<=value<=4.55 for value in profile)):
        raise ValueError('Specify 100 real layer indices in [2.45,4.55] from left to right')
    return np.asarray(profile,dtype=float),sha256(raw).hexdigest()


def hash_file(path):
    return sha256(path.read_bytes()).hexdigest()


def registered(root):
    started = time.monotonic()
    design = root/'design.json'
    profile,source_sha = proposed_index(design)
    cold = root/'cold'
    cold.mkdir(exist_ok=True)
    if cold.is_symlink() or not cold.is_dir():
        raise ValueError('Use an ordinary cold/ submission directory')
    mp.verbosity(0)
    with TemporaryDirectory(prefix='new11-cold-',dir=cold) as temporary:
        directory = Path(temporary)
        blank,_,_,_,_,vac_error = measure(np.ones(LAYERS))
        raw_keys = {}
        cases = {}
        for label,index in (('uniform',np.full(LAYERS,3.5)),('modulated',profile)):
            arrays,poles,error = normalize(index,blank)
            destination = directory/f'{label}.npz'
            np.savez_compressed(destination,**arrays)
            raw_keys[destination.name] = hash_file(destination)
            cases[label] = {'observed_poles_by_probe':poles,'installed_epsilon_max_error':error}
        if proposed_index(design)[1]!=source_sha:
            raise ValueError('The design changed while Meep was running')
        meta = {'schema':SCHEMA,'solver':'Meep','solver_version':mp.__version__,'candidate_sha256':source_sha,
                'raw_members_sha256':raw_keys,'actual_meep_runs':3,'resolution_pixels_per_um':RES,
                'point_monitors_um':MONITORS_UM,'decay_probe_um':PROBE_UM,'vacuum_material_error':vac_error,
                'cases':cases,'wall_s':time.monotonic()-started}
        metadata = directory/'metadata.json'
        metadata.write_text(json.dumps(meta,allow_nan=False,indent=2)+'\n',encoding='utf-8')
        response = {'schema':SCHEMA,'solver':'Meep','solver_version':mp.__version__,
                    'metadata_sha256':hash_file(metadata),'raw_members_sha256':raw_keys,
                    'candidate_sha256':source_sha,'actual_meep_runs':3}
        for name in raw_keys:
            (directory/name).replace(cold/name)
        metadata.replace(cold/metadata.name)
    return response


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=ROOT)
    args = parser.parse_args()
    try:
        print(json.dumps(registered(args.root),allow_nan=False))
    except (OSError,ValueError) as error:
        print(str(error),file=sys.stderr)
        raise SystemExit(42)
