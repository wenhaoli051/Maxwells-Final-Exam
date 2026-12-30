#!/bin/sh
set -eu
exec /opt/em-suite/bin/em-fem-python -I -B -c '
import runpy, sys
sys.path.insert(0, "/app/public")
runpy.run_path("/app/public/file_format.py", run_name="__main__")
' "$@"
