#!/bin/sh
set -eu
exec /opt/em-suite/bin/em-fem-python -I -B /tests/native_grade.py
