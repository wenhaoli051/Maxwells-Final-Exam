#!/bin/sh
set -eu
umask 077
mkdir -p /logs/verifier
chmod 0700 /logs/verifier
python -I -B /tests/replay.py
chmod 0644 /logs/verifier/reward.txt /logs/verifier/report.json
chmod 0755 /logs/verifier
