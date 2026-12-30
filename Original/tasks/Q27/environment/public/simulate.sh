#!/bin/sh
set -eu
if [ "$#" -eq 0 ]; then
    set -- --design /app/submission/design.json
fi
exec /opt/em-suite/bin/em-fem-python -I -B -c '
import runpy, sys
sys.path.insert(0, "/app/public")
runpy.run_path("/app/public/simulate.py", run_name="__main__")
' "$@"
