FROM em-model-solvers:20261110-portable-r4
USER root
ENV PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
COPY . /tests/
RUN test -x /opt/em-suite/bin/em-fem-python && chmod 0755 /tests/test.sh && chmod -R go-w /tests
