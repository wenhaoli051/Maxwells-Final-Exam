#!/bin/bash
# An intentionally weak optical system for a transport test. This is not a reference prescription.
set -euo pipefail
cd /app/submission
optics-python -I -B - <<'PY'
import json,pathlib
design=dict(schema='q14_prescription_v1',
            surfaces=[dict(radius_mm=x,semi_diameter_mm=10.) for x in (180.,-180.,180.,-180.,180.,-180.)],
            gaps_mm=[4.,4.,4.,4.,4.],glass=['N-BK7']*3,
            stop=dict(after_surface=2,z_mm=6.,semi_diameter_mm=3.))
pathlib.Path('prescription.json').write_text(json.dumps(design))
PY
simulate > /tmp/trace.json
optics-python -I -B - <<'PY'
import json,pathlib
r=json.loads(pathlib.Path('/tmp/trace.json').read_bytes())
assert r['status']=='simulated' and r['solver']=='Optiland' and r['field_wavelength_combinations']==9
print('Optiland finished 9 field/wavelength pairs.')
PY

