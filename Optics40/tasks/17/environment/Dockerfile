FROM optics40-public/lens:r2-a9a456795281
USER root
ENV PATH="/opt/q14/bin:/usr/local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin" LANG=C.UTF-8 HOME=/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl PYTHONUNBUFFERED=1 PYTHONPATH=/app/public
ENV NUMBA_NUM_THREADS=1 NUMBA_CACHE_DIR=/tmp/q14-numba QT_QPA_PLATFORM=offscreen refractiveindexinfodb=/opt/q14/share/refractiveindex-info
ENV PATH="/opt/h-python:$PATH"
COPY public/ /app/public/
RUN --network=none install -d -m 0755 -o 65534 -g 65534 /app/submission && \
    find /app/public -type d -exec chmod 0555 {} + && \
    find /app/public -type f -exec chmod 0444 {} + && \
    find /app/public -type f -name "*.sh" -exec chmod 0555 {} + && \
    mkdir -p /opt/h-python && \
    printf '%s\n' '#!/bin/sh' 'exec /opt/q14/bin/python3 "$@"' > /opt/h-python/python && \
    chmod 755 /opt/h-python/python && \
    ln -s /opt/h-python/python /opt/h-python/python3 && \
    printf '%s\n' '#!/bin/sh' 'exec /opt/q14/bin/python3 "$@"' > /usr/local/bin/optics-python && chmod 755 /usr/local/bin/optics-python
WORKDIR /app/submission
CMD ["sleep", "infinity"]
LABEL optics40.build="a9e93ea713bd5b590540b0daedfb0c6246a8972f3c87f7d738756ee823422741"
