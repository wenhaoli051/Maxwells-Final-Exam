#!/bin/bash
set -eu
cd /tests
mkdir -p /logs/verifier
ln -s /app/public public
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
/opt/em-suite/fem/bin/python3 -I /tests/judge.py check.py
