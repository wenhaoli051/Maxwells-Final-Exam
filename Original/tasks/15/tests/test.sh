#!/bin/sh
set -eu
cd /tests
/opt/q14/bin/python -I -B /tests/grade.py
exec /opt/q14/bin/python -I -B /tests/require_solver.py
