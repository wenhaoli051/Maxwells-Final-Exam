FROM em-harbor-science:py312-np1264-scipy1120
USER root
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
# This directory contains only the explicit public allowlist,never author inputs.
COPY public/ /app/input/
RUN useradd -m -u 1000 -s /bin/bash agent && mkdir -p /app/output && chown agent:agent /app/output && chmod 0755 /app /app/output && chmod -R a-w /app/input
RUN install -m 0444 /app/input/public_io.py /usr/local/lib/python3.12/site-packages/public_io.py
USER agent
CMD ["sleep", "infinity"]
