"""Protected, geometry-bound periodic and finite structure Meep run."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parent))
import meep as mp
import numpy as np

from format import canonical
from open_field import open_field
from periodic_field import band_probe
from study import parse_study, sha


SCHEMA='new06-meep-fibre-v1'


def run(root):
    p=root/'design.json'
    evidence=root/'study.json'
    binding,study_hash=sha(p),sha(evidence)
    geom=canonical(p)
    declared=parse_study(evidence,len(geom['uniform_samples']))
    beta=geom['axial_slices']
    b=beta[1]
    cladding=geom['uniform_samples'][declared['mass_family_index']][1]
    radius,core=geom['evaluation_radius'],geom['core_radius']
    source=declared['source_frequency']
    mp.verbosity(0)
    output=root/'meep'
    output.mkdir(exist_ok=True)
    if output.is_symlink():
        raise ValueError('Use a local ordinary output directory')
    with TemporaryDirectory(prefix='meep-run-',dir=output) as folder:
        step=Path(folder)
        periodic=[band_probe(cladding,declared['reduced_k'],z,windows,r)
                  for z,windows,r in zip(beta,declared['frequency_windows_meep'],(60,22,60),strict=True)]
        spatial={}
        hashes={}
        for key in ('vortex','unwound'):
            a=step/(key+'.npz')
            metadata,arrays=open_field(geom[key],b,source,radius,core,22)
            np.savez_compressed(a,**arrays)
            spatial[key]=metadata
            hashes[a.name]=sha(a)
            a.replace(output/a.name)
        if sha(p)!=binding or sha(evidence)!=study_hash:
            raise ValueError('Simulation input changed before output publication')
        metadata=step/'metadata.json'
        metadata.write_text(json.dumps({'schema':SCHEMA,'candidate_sha256':binding,'study_sha256':study_hash,
                                       'periodic':periodic,'finite':spatial,'raw_members_sha256':hashes},
                                      indent=2,allow_nan=False)+'\n',encoding='utf-8')
        metadata.replace(output/'metadata.json')
    return {'schema':SCHEMA,'solver':'Meep','solver_version':mp.__version__,
            'candidate_sha256':binding,'study_sha256':study_hash,
            'metadata_sha256':sha(output/'metadata.json'),'raw_members_sha256':hashes,
            'execution_mode':'fresh_structure_solve','archive_manifest_sha256':None,
            'archive_case':None,'meep_runs':5}


if __name__=='__main__':
    try:
        print(json.dumps(run(Path('/app/submission')),allow_nan=False))
    except (ValueError, FileNotFoundError) as e:
        print(str(e),file=sys.stderr)
        raise SystemExit(42)
