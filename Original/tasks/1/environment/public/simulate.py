"""Registered FDTD calculation bound to the proposed grating and mask container."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from format import InvalidProposal,file_hash,parse
from meep_grating import INDEX,PERIOD,mp,reduce,save_bulk,solve,structure


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root",type=Path,default=Path("/app/submission"))
    a=cli.parse_args()
    path=a.root/"design.json"
    initial=file_hash(path)
    h,_=parse(path)
    root=a.root/"grating"
    root.mkdir(exist_ok=True)
    if root.is_symlink():
        raise InvalidProposal("Use a local grating directory.")
    mp.verbosity(0)
    with tempfile.TemporaryDirectory(prefix="grating_",dir=root) as cl:
        out=Path(cl)
        ref=solve([],36)
        run=solve(structure(h),36,incident=ref[3])
        readout=reduce(ref,run)
        members={k:save_bulk(out,k,r)["sha256"] for k,r in (("vacuum",ref),("device",run))}
        if file_hash(path)!=initial:
            raise InvalidProposal("design.json changed while Meep was running.")
        metadata={"solver_schema":"new01-meep-stwp-v1","solver":"Meep","meep_version":mp.__version__,
                  "candidate_sha256":initial,"period":PERIOD,"ridge_index":INDEX,
                  "geometry_heights":h,"resolution":36,"actual_meep_runs":2,
                  "normalization":"incident vacuum identical line source, two monitor planes each side",
                  "raw_members_sha256":members,"physical_readout":readout}
        (out/"metadata.json").write_text(json.dumps(metadata,indent=2,allow_nan=False)+"\n",encoding="utf-8")
        for name in ("vacuum.npz","device.npz","metadata.json"):
            (out/name).replace(root/name)
    print(json.dumps({"schema":"new01-meep-stwp-v1","solver":"Meep","solver_version":mp.__version__,
                      "candidate_sha256":initial,"metadata_sha256":file_hash(root/"metadata.json"),
                      "raw_members_sha256":members,"meep_runs":2},allow_nan=False))


if __name__=="__main__":
    try:
        main()
    except (InvalidProposal,OSError) as e:
        print(str(e),file=sys.stderr)
        raise SystemExit(42)
