FROM optics40-public/em:r2-145311be6834
USER root
ENV PATH="/opt/em-suite/bin:/usr/local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin" LANG=C.UTF-8 HOME=/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl PYTHONUNBUFFERED=1 PYTHONPATH=/app/public
ENV PATH="/opt/tenq/bin:$PATH"
COPY public/ /app/public/
RUN --network=none install -d -m 0755 -o 65534 -g 65534 /app/submission && \
    find /app/public -type d -exec chmod 0555 {} + && \
    find /app/public -type f -exec chmod 0444 {} + && \
    find /app/public -type f -name "*.sh" -exec chmod 0555 {} + && \
    mkdir -p /opt/tenq/bin && \
    printf '%s\n' '#!/bin/sh' 'exec /opt/em-suite/bin/em-fem-python "$@"' > /opt/tenq/bin/python && \
    chmod 755 /opt/tenq/bin/python && \
    ln -s /opt/tenq/bin/python /opt/tenq/bin/python3 && \
    printf '%s\n' '#!/bin/sh' 'exec /opt/em-suite/bin/em-fem-python "$@"' > /usr/local/bin/optics-python && chmod 755 /usr/local/bin/optics-python
WORKDIR /app/submission
CMD ["sleep", "infinity"]
LABEL optics40.build="a3e831b1993413258fd38ac343c056ec313d7d5fe73e6e346da86e1088f57568"
