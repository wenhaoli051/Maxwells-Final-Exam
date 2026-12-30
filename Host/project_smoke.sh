#!/bin/sh
# Host evidence smoke test. Exercises the real scientific libraries but deliberately
# submits neither a Weyl point nor a working isolator. Expect a scientific zero.
set -eu
cd /app/submission
if [ -f /app/q01/public/make_execution_request.py ]; then
    public=/app/q01/public
    geometry=layout.json
    printf '%s\n' '{"schema_version":"q01-explicit-geometry-v3","axial_ratio":1.5,"epsilon_r":2.8,"solids":[{"kind":"box","center_mm":[0,0,0],"size_mm":[0.5,0.5,0.5]}],"voids":[]}' > "$geometry"
else
    public=/app/public
    geometry=design.json
    printf '%s\n' '{"purpose":"smoke-only","epsilon_r":2.8}' > "$geometry"
fi
cat > driver.py <<'PY'
import json, pathlib, subprocess, sys
import ngsolve as ng
from netgen.geom2d import unit_square
g=json.loads(pathlib.Path(sys.argv[1]).read_bytes())
out=pathlib.Path(sys.argv[2])
mesh=ng.Mesh(unit_square.GenerateMesh(maxh=0.3))
value=ng.Integrate(ng.CoefficientFunction(g['epsilon_r']),mesh)
assert abs(value-g['epsilon_r']) < 1.e-7
(out/'mesh.json').write_text(json.dumps(dict(elements=mesh.ne,integral=value)))
if g.get('purpose')=='smoke-only':
    script="""
import json, meep as mp, sys
s=mp.Simulation(cell_size=mp.Vector3(0,0,4),dimensions=1,resolution=10,
                default_material=mp.Medium(epsilon=float(sys.argv[1])),
                sources=[mp.Source(mp.ContinuousSource(frequency=1),component=mp.Ex,center=mp.Vector3())])
s.run(until=0.5)
with open("sample.json","w") as out:
    json.dump(dict(time=s.meep_time(),field=abs(s.get_field_point(mp.Ex,mp.Vector3()))),out)
"""
    subprocess.run(['/opt/em-suite/bin/em-fdtd-python','-I','-B','-c',script,str(g['epsilon_r'])],check=True,cwd=out)
PY
/opt/em-suite/bin/em-fem-python -I -B "$public/make_execution_request.py" \
    --root /app/submission --source driver.py --geometry "$geometry" \
    -- /opt/em-suite/bin/em-fem-python -E -s -B @source/driver.py @geometry @output
run_student_code > execution_receipt.json
/opt/em-suite/bin/em-fem-python -I -B - "$geometry" <<'PY'
import json,pathlib,sys
p=pathlib.Path
r=json.loads(p('execution_receipt.json').read_bytes())
assert r.get('status')=='execution_recorded' and r['exit_code']==0,r
out=p(r['output_relative_path'])
print((out/'mesh.json').read_text())
if sys.argv[1]=='layout.json':
    import ngsolve as ng
    submission=dict(schema_version="q01-weyl-design-v3",geometry=dict(variant="explicit_pec"),nodes=[],
        solver=dict(name="NGSolve",version=str(getattr(ng,"__version__","local")),
                    discretization="Test mesh integral only",launch_command="run_student_code"),
        evidence=dict(report="report.md",geometry="layout.json",program_source="driver.py",execution_receipt="execution_receipt.json"))
    p('submission.json').write_text(json.dumps(submission))
else:
    print((out/'sample.json').read_text())
    p('observations.json').write_text(json.dumps(dict(example_only=True)))
p('report.md').write_text("Software integration test only. No claim of a complete physical design.")
PY

