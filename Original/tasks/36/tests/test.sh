#!/bin/sh
set -eu
umask 077
mkdir -p /logs/verifier
chmod 0700 /logs/verifier
rm -f /logs/verifier/reward.txt /logs/verifier/reward.json /logs/verifier/report.json
python -I -B /tests/replay.py --submission /app/output/solve.py --report /logs/verifier/report.json --reward /logs/verifier/reward.txt
chmod 0644 /logs/verifier/reward.txt /logs/verifier/report.json
chmod 0755 /logs/verifier
