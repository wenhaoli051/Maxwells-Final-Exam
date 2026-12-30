FROM cc21326-claude50-base-new06:20261201-r1
USER root
WORKDIR /app
RUN rm -r /app/public && mkdir -p /app/public /app/submission /opt/h-python && printf '#!/bin/sh\nexec /opt/em-suite/fem/bin/python3 "$@"\n' > /opt/h-python/python3 && chmod 755 /opt/h-python/python3 && ln -s /opt/h-python/python3 /opt/h-python/python && chown 65534:65534 /app/submission
COPY public/ /app/public/
RUN chmod -R a=rX /app/public
ENV PATH="/opt/h-python:${PATH}" PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg
WORKDIR /app/submission
