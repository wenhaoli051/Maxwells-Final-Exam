FROM optics40-public/numerics:r2-281d1ed8fea7
USER root
ENV PATH="/usr/local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin" LANG=C.UTF-8 HOME=/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl PYTHONUNBUFFERED=1 PYTHONPATH=/app/input
COPY public/ /app/input/
RUN --network=none install -d -m 0755 -o 65534 -g 65534 /app/output && \
    find /app/input -type d -exec chmod 0555 {} + && \
    find /app/input -type f -exec chmod 0444 {} + && \
    find /app/input -type f -name "*.sh" -exec chmod 0555 {} + && \
    install -m 0444 /app/input/optics_math.py /usr/local/lib/python3.12/site-packages/optics_math.py && \
    install -m 0444 /app/input/collection_tools.py /usr/local/lib/python3.12/site-packages/collection_tools.py && \
    printf '%s\n' '#!/bin/sh' 'exec /usr/local/bin/python3 "$@"' > /usr/local/bin/optics-python && chmod 755 /usr/local/bin/optics-python
WORKDIR /app
CMD ["sleep", "infinity"]
LABEL optics40.build="a28b6059fdeeaa3659126ad1e96662d54921a4ddee539e1e0ac5dc3529404986"
