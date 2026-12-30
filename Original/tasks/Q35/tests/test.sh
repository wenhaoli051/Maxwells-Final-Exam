#!/bin/sh
set -eu
/opt/em-suite/bin/em-fem-python -I -B -c '
import os,runpy,sys
cpus=sorted(os.sched_getaffinity(0))
os.sched_setaffinity(0,set(cpus[:6]))
sys.path.insert(0, "/tests")
runpy.run_path("/tests/grade.py",run_name="__main__")
'
NGS_VERSION=$(/opt/em-suite/bin/em-fem-python -I -B -c 'import ngsolve; print(ngsolve.__version__)')
exec /opt/em-suite/bin/em-fem-python -I -B /tests/require_structure_solver.py design.json details.json NGSolve "$NGS_VERSION"
