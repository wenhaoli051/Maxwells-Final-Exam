#!/bin/sh
set -eu
mkdir -p /logs/verifier
# This public check never reads answers or assigns a scientific score.
if test -n "$(find /app/submission -xdev -maxdepth 8 -type f -size +0c -print -quit)"; then found=1; else found=0; fi
printf '{"submission_present":%s}\n' "$found" > /logs/verifier/reward.json
printf '{"submission_present":%s,"scientific_score":null,"mode":"public_practice"}\n' "$found" > /logs/verifier/public_status.json
