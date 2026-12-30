FROM em-model-solvers:20261110-portable-r4
USER root
ENV PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
COPY requirements-format.txt /opt/q01-format-requirements.txt
COPY wheels/ /opt/q01-format-wheels/
RUN /opt/em-suite/bin/em-fem-python -m pip install --no-index --find-links=/opt/q01-format-wheels -r /opt/q01-format-requirements.txt \
    && /opt/em-suite/bin/em-fem-python -I -B -c 'from importlib.metadata import version; import jsonschema; expected={"jsonschema":"4.23.0","attrs":"24.2.0","jsonschema-specifications":"2023.12.1","referencing":"0.35.1","rpds-py":"0.20.0"}; assert all(version(k)==v for k,v in expected.items())' \
    && rm -rf /opt/q01-format-wheels
COPY . /tests/
RUN rm -rf /tests/wheels && chmod 0755 /tests/test.sh && chmod -R go-w /tests && ln -s /opt/em-suite/bin/em-fem-python /usr/local/bin/q01-python
