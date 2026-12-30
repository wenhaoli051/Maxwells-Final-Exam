"""Registered Meep run for a submitted symmetric directional-coupler design."""

import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import time

import meep as mp
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import coupler_ports as local
import coupler_ports_long_r1 as optical
from validate import ROOT, design


LEFT_RIGHT = np.array([2,3,0,1])
TOP_BOTTOM = np.array([1,0,3,2])


def digest(path):
    with path.open('rb') as stream:
        state=sha256()
        for chunk in iter(lambda:stream.read(1024**2),b''):
            state.update(chunk)
    return state.hexdigest()


@contextmanager
def chamber(mask):
    change=mask['taper_um']-optical.LENGTH
    settings={'W':mask['width_um'],'GAP':mask['gap_um'],'LENGTH':mask['taper_um'],
              'XEND':optical.XEND+change,'XMON':optical.XMON+change,'SOURCE_X':optical.SOURCE_X+change}
    x=settings['XMON']
    y=optical.SEP
    settings['PLANES']=((-x,y),(-x,-y),(x,y),(x,-y))
    previous={k:getattr(optical,k) for k in settings}
    width=local.W
    local.W=mask['width_um']
    for k,v in settings.items():
        setattr(optical,k,v)
    try:
        yield
    finally:
        local.W=width
        for k,v in previous.items():
            setattr(optical,k,v)


def symmetry():
    geometry=optical.structures(True)
    def sorted_vertices(prism, signs):
        return sorted((signs[0]*q.x,signs[1]*q.y,q.z) for q in prism.vertices)
    bottom,top=geometry
    if (sorted_vertices(bottom,(1,1))!=sorted_vertices(top,(1,-1))
            or any(sorted_vertices(q,(1,1))!=sorted_vertices(q,(-1,1)) for q in geometry)):
        raise ValueError('Exact mask symmetry is not present')
    positions=np.asarray(optical.PLANES)
    if not (np.array_equal(positions[LEFT_RIGHT],positions*[-1,1]) and
            np.array_equal(positions[TOP_BOTTOM],positions*[1,-1])):
        raise ValueError('The modal reference planes do not have the exact mask symmetries')


def measure(mask, destination, source_port=0):
    if source_port not in (0,2):
        raise ValueError('Use one of the upper guide input ports')
    mp.verbosity(0)
    with chamber(mask):
        symmetry()
        blank,beta_ratio,power_blank,_=optical.diagnose(False,source_port)
        current,_,power_device,field=optical.diagnose(True,source_port)
        measured=local.directional_data(blank,current,source_port)
        beta,group=local.phase_constant(beta_ratio)
        planes=optical.PLANES
        box=[2*optical.XEND,2*optical.YEND]
    left=source_port==0
    normalization=power_blank[0] if left else -power_blank[1]
    if (normalization<=0.).any() or not np.isfinite(normalization).all():
        raise ValueError('The matched straight-guide flux does not resolve positive incident power')
    column0=measured if left else measured[LEFT_RIGHT]
    column2=column0[LEFT_RIGHT]
    response=np.stack((column0,column0[TOP_BOTTOM],column2,column2[TOP_BOTTOM]),axis=1)
    outward=np.array([-1.,1.,-1.,1.])[:,None]*power_device/normalization
    np.savez_compressed(destination,frequency_cycles_um=local.FS,scattering=response,incident_flux=normalization,
                        raw_fields=current,straight_fields=blank,transverse_field=field,raw_closed_flux=power_device,
                        raw_straight_flux=power_blank,box_outward_flux=outward,beta=beta,group_index=group)
    return {'measured_input_port':source_port,'other_ports_from_exact_mask_symmetry':True,'fdtd_resolution_pixels_per_um':28,
            'reference_planes_um':planes,'cell_um':box,'frequency_cycles_per_um':local.FS.tolist(),
            'source_type':'ordinary current plus electric and magnetic mode projection','s_real_imag':local.compact(response),
            'largest_frequency_singular_value':float(np.linalg.svd(np.moveaxis(response,-1,0),compute_uv=False)[:,0].max()),
            'maximum_closed_normalized_flux_residual':float(np.max(abs(outward.sum(axis=0))))}


def registered(root):
    path=root/'design.json'
    original=digest(path)
    proposal=design(path)
    area=root/'meep'
    area.mkdir(exist_ok=True)
    if area.is_symlink() or not area.is_dir():
        raise ValueError('Use the ordinary meep/ submission directory')
    started=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='coupler-',dir=area) as directory:
        staging=Path(directory)
        arrays=staging/'complex_ports.npz'
        measured=measure(proposal,arrays)
        if digest(path)!=original:
            raise ValueError('The input design changed while Meep was running')
        metadata={'schema':'new10-meep-ports-v1','solver':'Meep','solver_version':mp.__version__,'candidate_sha256':original,
                  'raw_members_sha256':{arrays.name:digest(arrays)},'actual_meep_runs':2,
                  'wall_s':time.monotonic()-started,'readout':measured}
        metadata_path=staging/'metadata.json'
        metadata_path.write_text(json.dumps(metadata,indent=2,allow_nan=False)+'\n',encoding='utf-8')
        metadata['metadata_sha256']=digest(metadata_path)
        arrays.replace(area/arrays.name)
        metadata_path.replace(area/metadata_path.name)
    return {k:v for k,v in metadata.items() if k!='readout'}


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--root',type=Path,default=ROOT)
    option=cli.parse_args()
    try:
        print(json.dumps(registered(option.root),allow_nan=False))
    except (OSError,ValueError) as error:
        print(str(error),file=sys.stderr)
        raise SystemExit(42)
