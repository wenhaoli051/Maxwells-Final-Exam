"""Run actual SuperLU wave propagation in the declared Q27 dielectric waveguide."""

import argparse
from dataclasses import replace
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))

import numpy as np
import scipy

from file_format import InvalidSubmission,parse_drives,read_json
from waveguide import Guide,deposition,scipy_fields,targets


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--seed",type=int,default=409)
    cli.add_argument("--frequency",type=float,action="append")
    cli.add_argument("--fine",action="store_true")
    cli.add_argument("--design",type=Path,help="exercise the final design on all 17 declared design frequencies")
    cli.add_argument("--output",type=Path,help="optional output NPZ outside the submission directory")
    c=cli.parse_args()
    if c.design is None and not c.frequency and not c.fine and c.seed==409:
        c.design=Path("/app/submission/design.json")
    if not 0<=c.seed<65536:
        cli.error("seed must be in [0,65535]")
    if c.design is not None:
        if c.fine or c.frequency or c.seed!=409:
            cli.error("a full final-design run fixes the primary grid, seed, and training frequency list")
        vecs=parse_drives(read_json(c.design))
        raw_sha=hashlib.sha256(c.design.read_bytes()).hexdigest()
        freqs=np.arange(92,109)/100
    else:
        vecs=None
        raw_sha=None
        freqs=np.array(c.frequency or [1.])
    if len(freqs)>17 or np.any(~np.isfinite(freqs)) or np.any((freqs<.92)|(freqs>1.08)):
        cli.error("one to seventeen frequencies in [.92,1.08] are allowed")
    g=replace(Guide(),seed=c.seed,h=1/12 if c.fine else .125)
    quadratures={k:[] for k in targets(g)}
    quadratures["transmission"]=[]
    evidence=[]
    for f in freqs:
        r=scipy_fields(g,float(f))
        if r["unitarity_error"]>1e-8:
            raise RuntimeError("The actual solver failed the lossless lead flux check")
        z=deposition(g,r["fields"])
        drive_energy={}
        for key,value in z.items():
            quadratures[key].append(value)
            if vecs and key in vecs:
                drive_energy[key]={band:float(np.linalg.norm(value@v)**2) for band,v in vecs[key].items()}
        quadratures["transmission"].append(r["t"])
        evidence.append({"frequency":float(f),"propagating":r["nprop"],"unitarity_error":r["unitarity_error"],
                         "applied_field_check":drive_energy})
    if c.output:
        x,y=g.coordinates
        payload={k:np.asarray(v) for k,v in quadratures.items()}
        np.savez_compressed(c.output,frequencies=freqs,x=x,y=y,epsilon=g.epsilon,**payload)
    print(json.dumps({"schema":'q27_superlu_waveguide_v1',"status":"ok","solver":"SciPy-SuperLU","version":scipy.__version__,"solver_version":scipy.__version__,"geometry_sha256":g.case_identity(),
                      "candidate_sha256":raw_sha,"frequency_runs":evidence},allow_nan=False))


if __name__=="__main__":
    try:
        main()
    except InvalidSubmission as error:
        print(str(error),file=sys.stderr)
        raise SystemExit(42)
