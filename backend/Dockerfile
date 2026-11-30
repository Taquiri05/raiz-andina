FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7 AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    FLASK_ENV=production

# Aplica las actualizaciones de Debian compatibles con la base fijada.
RUN apt-get update \
    && apt-get upgrade --yes --no-install-recommends \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' libzstd1)" ge '1.5.7+dfsg-1+deb13u1' \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN addgroup --system app && adduser --system --ingroup app app \
    && mkdir -p /app/var/correos && chown app:app /app/var /app/var/correos

COPY requirements.txt constraints.txt ./
# Las herramientas de instalación y sus dependencias vendorizadas quedan fuera del runtime.
RUN python -m pip install -r requirements.txt \
    && python -m pip check \
    && python -m pip uninstall --yes pip \
    && rm -f /usr/local/lib/python3.13/ensurepip/_bundled/pip-*.whl

COPY app ./app
COPY migrations ./migrations
COPY docs/openapi ./docs/openapi
COPY config.py run.py worker.py scheduler.py ./
COPY scripts/monitorear_rq.py ./scripts/

USER app
RUN python -c "import ssl; assert ssl.create_default_context().cert_store_stats()['x509_ca']"

EXPOSE 5000

# Flask-SocketIO usa threading + simple-websocket sobre gthread. Se mantiene
# un worker por contenedor: Gunicorn no garantiza afinidad Socket.IO entre sus
# workers. La concurrencia es de 8 hilos y el escalado es horizontal mediante
# réplicas coordinadas por Redis (SOCKETIO_MESSAGE_QUEUE).
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--worker-class", "gthread", "--workers", "1", "--threads", "8", "run:app"]

FROM runtime AS desarrollo
COPY seed.py ./

FROM runtime AS produccion

FROM produccion AS aws
COPY --chmod=0444 rds-us-east-2.crt /etc/ssl/rds-us-east-2.pem
COPY scripts/migrar_aws.py ./scripts/
