ARG AGENT_IMAGE=q14-triplet-optics-base:node4-codex-r2
FROM ${AGENT_IMAGE}

USER root
COPY require_solver.py grade.py verify_optics.py validate_prescription.py spec.json spec_grading.json thresholds.json perturbations.json /tests/
COPY --chmod=0755 test.sh /tests/test.sh
RUN chmod -R go-w /tests && chmod 0755 /tests/test.sh
WORKDIR /app/submission
