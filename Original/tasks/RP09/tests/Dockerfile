FROM em-harbor-science:py312-np1264-scipy1120
USER root
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
# Build a read-only filesystem for the child. No verifier, submissions, procfs, shared
# scratch, config, other executables or author files are present inside this tree.
RUN set -eu; r=/opt/replay-root; mkdir -p "$r/usr/local/bin" "$r/work" /tests /app/output /logs/verifier; \
    cp -a /usr/lib "$r/usr/"; cp -a /lib "$r/"; \
    if [ -e /usr/lib64 ]; then cp -a /usr/lib64 "$r/usr/"; fi; \
    if [ -e /lib64 ]; then cp -a /lib64 "$r/"; fi; \
    cp -a /usr/local/lib "$r/usr/local/"; cp /usr/local/bin/python3.12 "$r/usr/local/bin/"; \
    find "$r" -type d -exec chmod go-w {} +; \
    find "$r" -type f -exec chmod a-s,go-w {} +; chmod 0711 "$r/work"; \
    chmod 0700 /tests /logs/verifier; touch /tests/.rp01-verifier
WORKDIR /tests
COPY apply_serial_highs.py /tmp/apply_serial_highs.py
RUN python -B /tmp/apply_serial_highs.py && rm /tmp/apply_serial_highs.py
COPY bench.py physics.py sandbox_run.py isolation_helpers.py replay.py grading_status.py test.sh /tests/
RUN chmod 0700 /tests /tests/test.sh && chmod 0600 /tests/*.py
CMD ["sleep", "infinity"]
