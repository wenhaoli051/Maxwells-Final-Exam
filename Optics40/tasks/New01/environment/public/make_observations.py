import argparse
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from format import TIMES, PLANES, InvalidProposal


CASES=("correlated","deassociated")


def observations(trace):
    intensity=np.abs(trace)**2
    k=int(np.argmax(intensity))
    if k in (0,len(intensity)-1):
        raise InvalidProposal("The principal intensity maximum is outside the time interval.")
    lt,pk,rt=intensity[k-1:k+2]
    d=2*(lt-2*pk+rt)
    frac=(lt-rt)/d if d else 0.
    t=TIMES[k]+(frac if abs(frac)<=.5 else 0.)*(TIMES[1]-TIMES[0])
    half=pk/2
    before=np.flatnonzero(intensity[:k]<half)
    after=np.flatnonzero(intensity[k+1:]<half)
    if not before.size or not after.size:
        raise InvalidProposal("The main intensity peak has no resolved FWHM.")
    a=int(before[-1])
    b=int(after[0])+k+1
    c=lambda j:TIMES[j]+(TIMES[j+1]-TIMES[j])*(half-intensity[j])/(intensity[j+1]-intensity[j])
    return float(t),float(c(b-1)-c(a))


def main():
    p=argparse.ArgumentParser(description="Write observations.json from existing complex waveforms and supplied energy arrays.")
    p.add_argument("--root",type=Path,default=Path("/app/submission"))
    p.add_argument("--correlated-energy",type=float,nargs=5,required=True)
    p.add_argument("--deassociated-energy",type=float,nargs=5,required=True)
    args=p.parse_args()
    result={}
    with np.load(args.root/"waveforms.npz",allow_pickle=False) as n:
        for k,energies in zip(CASES,(args.correlated_energy,args.deassociated_energy),strict=True):
            result[k]=[]
            for z,u,energy in zip(PLANES,n[k],energies,strict=True):
                t,fwhm=observations(u)
                result[k].append({"plane":float(z),"peak":t,"FWHM":fwhm,"energy":energy})
    p=args.root/"observations.json"
    p.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("Saved observations.json. Run format.py to check the full submission.")


if __name__=="__main__":
    try:
        main()
    except (InvalidProposal,OSError,ValueError,KeyError) as exc:
        raise SystemExit(str(exc))
