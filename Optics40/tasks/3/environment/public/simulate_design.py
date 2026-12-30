"""Protected Q11 Meep entry from the exact saved design."""

import hashlib
import json
from pathlib import Path
import sys


PUBLIC = Path(__file__).resolve().parent
sys.path.insert(0,str(PUBLIC))

import meep as mp

from registered_observe import measure_registered
from validate_submission import validate


def main():
    spec = json.loads((PUBLIC/'spec.json').read_bytes())
    try:
        candidate, raw = validate(Path('/app/submission/design.json'),spec)
    except (ValueError,OSError,OverflowError) as exc:
        print(str(exc),file=sys.stderr)
        return 3
    mp.verbosity(0)
    measured = measure_registered(spec,candidate,100)
    result = {'schema':'q11_meep_current_r2','solver':'Meep','solver_version':mp.__version__,
              'candidate_sha256':hashlib.sha256(raw).hexdigest(),
              'nominal':{key:value for key,value in measured.items() if not key.startswith('near_')},
              'near_field':measured['near_scattered']}
    print(json.dumps(result,allow_nan=False))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
