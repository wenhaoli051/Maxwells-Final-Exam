FROM em-model-solvers:20261110-portable-r4
USER root
COPY . /tests/
RUN chmod 0755 /tests/test.sh && chmod -R go-w /tests
