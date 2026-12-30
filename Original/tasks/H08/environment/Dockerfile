FROM em-harbor-science:wave13-1219-r1
USER root
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
# Harbor builds this directory only; it contains no author or private inputs.
COPY public/ /app/input/
RUN useradd -m -u 1000 -s /bin/bash agent && mkdir -p /app/output && chown agent:agent /app/output && chmod 0755 /app /app/output && find /app/input -type d -exec chmod 0555 {} + && find /app/input -type f -exec chmod 0444 {} +
USER agent
RUN python -I -B -c "import numpy,scipy,scipy.signal"
CMD ["sleep", "infinity"]
