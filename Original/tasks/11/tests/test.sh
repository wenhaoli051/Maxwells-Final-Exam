#!/bin/sh
set -eu
cd /tests
exec /opt/em-suite/bin/em-fem-python -B /tests/native_verifier.py
