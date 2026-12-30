#!/bin/sh
set -eu
exec /opt/em-suite/bin/em-fem-python -B /tests/verify.py --mpi 8
