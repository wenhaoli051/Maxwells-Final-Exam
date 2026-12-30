#!/bin/sh
set -eu
exec /opt/em-suite/bin/em-fdtd-python -I -B /tests/grade.py
