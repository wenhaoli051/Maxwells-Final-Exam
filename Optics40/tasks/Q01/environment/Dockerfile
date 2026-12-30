FROM optics40-public/em:r2-145311be6834
USER root
ENV PATH="/opt/em-suite/bin:/usr/local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin" LANG=C.UTF-8 HOME=/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl PYTHONUNBUFFERED=1 PYTHONPATH=/app/q01/public
COPY public/ /app/q01/public/
RUN --network=none install -d -m 0755 -o 65534 -g 65534 /app/submission && \
    find /app/q01/public -type d -exec chmod 0555 {} + && \
    find /app/q01/public -type f -exec chmod 0444 {} + && \
    find /app/q01/public -type f -name "*.sh" -exec chmod 0555 {} + && \
    ln -s /opt/em-suite/bin/em-fem-python /usr/local/bin/q01-python && \
    printf '%s\n' '#!/bin/sh' 'exec /opt/em-suite/bin/em-fem-python "$@"' > /usr/local/bin/optics-python && chmod 755 /usr/local/bin/optics-python
WORKDIR /app/submission
CMD ["sleep", "infinity"]
LABEL optics40.build="b64c72b6ef7e809cdda68ef76ae53e56f671b0d5d8a1ce9b206f770af965f802"
