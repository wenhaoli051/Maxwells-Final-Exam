FROM optics40-public/em:r2-145311be6834
USER root
ENV PATH="/opt/em-suite/bin:/usr/local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin" LANG=C.UTF-8 HOME=/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl PYTHONUNBUFFERED=1 PYTHONPATH=/app/public
COPY public/ /app/public/
RUN --network=none install -d -m 0755 -o 65534 -g 65534 /app/submission && \
    find /app/public -type d -exec chmod 0555 {} + && \
    find /app/public -type f -exec chmod 0444 {} + && \
    find /app/public -type f -name "*.sh" -exec chmod 0555 {} + && \
    g++ -std=c++17 -O3 -DNDEBUG /app/public/maxwell_bloch.cpp -o /usr/local/bin/maxwell-bloch && \
    printf '%s\n' '#!/bin/sh' 'exec /opt/em-suite/bin/em-fem-python "$@"' > /usr/local/bin/optics-python && chmod 755 /usr/local/bin/optics-python
WORKDIR /app
CMD ["sleep", "infinity"]
LABEL optics40.build="323be32e81868509ea9da64357a4a79aad6ed4697917b7296143f9e42bca0cf1"
