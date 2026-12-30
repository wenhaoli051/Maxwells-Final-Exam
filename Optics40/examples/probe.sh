#!/bin/bash
# Public exercise sample only. Run with lab.py run Q30 or another task.
set -euo pipefail
output=/app/submission
if [ -d /app/output ]; then output=/app/output; fi
cd "$output"
optics-python -B - <<'PY'
import json, pathlib, numpy as np
x=np.linalg.solve([[3.,1.],[1.,2.]],[5.,5.])
r=dict(sample_only=True,x=x.tolist(),residual=float(np.linalg.norm(np.array([[3.,1.],[1.,2.]])@x-[5.,5.])))
pathlib.Path("example.json").write_text(json.dumps(r)+"\n")
print(r)
PY
