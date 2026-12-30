#!/bin/sh
set -eu
exec /opt/em-suite/bin/em-fem-python -B /tests/native_check.py
