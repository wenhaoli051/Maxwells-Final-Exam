#!/bin/sh
set -eu
exec /opt/em-suite/bin/em-fem-python -I -B /tests/grade.py /app/submission /logs/verifier
