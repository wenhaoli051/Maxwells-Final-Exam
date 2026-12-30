#!/bin/sh
set -eu
cd /tests
exec /usr/local/bin/q01-python -B /tests/verify_q01.py
