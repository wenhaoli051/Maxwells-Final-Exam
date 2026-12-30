FROM new03-self-modeled-agent:3h-astra-r1
USER root
ENV PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
COPY . /tests/
RUN chmod 0755 /tests/test.sh && chmod -R go-w /tests
