"""Run NGSolve on physical Q30 taper slices and analyse longitudinal transfer."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))

import numpy as np

from cross_sections import propagate,setup_grid,solve_slice,transfer_stats
from file_format import InvalidDesign,design_record,read_json
from lantern_geometry import taper_ratio


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--design",type=Path,default=Path("/app/submission/design.json"))
    p.add_argument("--wavelength",type=float,default=1.37)
    p.add_argument("--sections",type=int,default=17)
    p.add_argument("--fine",action="store_true")
    p.add_argument("--out",type=Path)
    c=p.parse_args()
    if not 1.30<=c.wavelength<=1.44 or not 9<=c.sections<=49:
        p.error("Use 9 to 49 physical slices and wavelengths in [1.30,1.44] um")
    d,length,mapping=design_record(read_json(c.design))
    digest=hashlib.sha256(c.design.read_bytes()).hexdigest()
    if c.fine:
        box,num,h,retained=23.5,152,.75,14
    else:
        box,num,h,retained=21.5,132,.94,11
    points=setup_grid(box,num)
    s_axis=taper_ratio(np.linspace(0,1,c.sections),d.alpha)
    bank=[solve_slice(float(s),d,c.wavelength,points,h=h,retained=retained,threads=6) for s in s_axis]
    metrics={}
    matrices={}
    for tag,L in (("long",length),("short",1600.)):
        result=propagate(d,c.wavelength,L,bank,points)
        stats=transfer_stats(result["T"])
        metrics[tag]={"length_um":L,"end_guided":result["ports"]["guided_end"],"input_purity":result["ports"]["input_purity"].tolist(),
                      "relative_bank_power":result["remaining"][-1].tolist()}
        if stats:
            metrics[tag].update(power_matrix=stats["P"].tolist(),min_singular_power=stats["min_singular_power"],
                                mdl_db=stats["mdl_db"],worst_input=np.column_stack([stats["worst_state"].real,
                                                                                  stats["worst_state"].imag]).tolist())
            matrices[f"{tag}_T"]=result["T"]
    if c.out:
        np.savez_compressed(c.out,x=points["x"],y=points["y"],ratio=s_axis,beta=np.asarray([b.beta for b in bank]),
                            field_in=bank[0].functions,field_out=bank[-1].functions,**matrices)
    import ngsolve
    print(json.dumps({"schema":'q30_ngsolve_photonic_lantern_v1',"status":"ok","solver":"NGSolve","version":ngsolve.__version__,"solver_version":ngsolve.__version__,
                      "candidate_sha256":digest,"geometry_sha256":d.identity(),"wavelength_um":c.wavelength,
                      "slice_count":len(bank),"maximum_ndof":max(b.ndof for b in bank),"results":metrics},allow_nan=False))


if __name__=="__main__":
    try:
        main()
    except InvalidDesign as error:
        print(str(error),file=sys.stderr)
        raise SystemExit(42)
