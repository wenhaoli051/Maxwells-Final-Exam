FROM optics40-public/em:r2-145311be6834
USER root
ENV PATH="/opt/em-suite/bin:/usr/local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin" LANG=C.UTF-8 HOME=/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl PYTHONUNBUFFERED=1 PYTHONPATH=/app/public
COPY public/ /app/public/
RUN --network=none install -d -m 0755 -o 65534 -g 65534 /app/submission && \
    find /app/public -type d -exec chmod 0555 {} + && \
    find /app/public -type f -exec chmod 0444 {} + && \
    find /app/public -type f -name "*.sh" -exec chmod 0555 {} + && \
    printf '%s\n' '#!/bin/sh' 'exec /opt/em-suite/bin/em-fem-python "$@"' > /usr/local/bin/optics-python && chmod 755 /usr/local/bin/optics-python
WORKDIR /app
CMD ["sleep", "infinity"]
LABEL optics40.build="d05afd38321e3f357ab0a98c20b1162ca50f5599933534bd81f0c7876c5c0188"
