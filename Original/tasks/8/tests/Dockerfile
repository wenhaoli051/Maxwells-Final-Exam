FROM em-harbor-science:wave13-1219-r1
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
    chmod 0700 /tests /logs/verifier; touch /tests/.optics-v1-verifier
RUN MPLCONFIGDIR=/opt/font-lists python -I -B -c "import matplotlib.font_manager" && test -s /opt/font-lists/fontlist-v*.json
WORKDIR /tests
COPY science.py sandbox_run.py isolation_helpers.py replay.py test.sh /tests/
RUN chmod 0700 /tests /tests/test.sh && chmod 0600 /tests/*.py
CMD ["sleep", "infinity"]
