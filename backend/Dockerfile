FROM python:3.13-alpine3.24@sha256:9ef1a599f863231c3d91e941389bfdc4a2d6070557243d54df1a4e57015b960e AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    FLASK_ENV=production

# Mantiene libuuid corregida para los cuatro CVE de util-linux en Alpine.
RUN apk upgrade --no-cache \
    && libuuid_version="$(apk info -v | sed -n 's/^libuuid-//p')" \
    && libuuid_cmp="$(apk version --test "$libuuid_version" 2.42.3-r1)" \
    && { [ "$libuuid_cmp" = '=' ] || [ "$libuuid_cmp" = '>' ]; }

WORKDIR /app

RUN addgroup -S app && adduser -S -G app app \
    && mkdir -p /app/var/correos && chown app:app /app/var /app/var/correos

COPY requirements.txt constraints.txt ./
# Compila Pillow con las bibliotecas de Alpine, incluido Zstandard corregido
# para CVE-2026-124851. Los compiladores y pip quedan fuera del runtime.
RUN apk add --no-cache freetype lcms2 libavif libjpeg-turbo libwebp libwebpdemux libwebpmux libxcb openjpeg tiff 'zstd-libs>=1.6.0' \
    && apk add --no-cache --virtual .pillow-build-deps build-base freetype-dev lcms2-dev libavif-dev \
        libjpeg-turbo-dev libwebp-dev libxcb-dev openjpeg-dev tiff-dev zlib-dev \
    && python -m pip install --no-binary=pillow -r requirements.txt \
    && python -m pip check \
    && apk del .pillow-build-deps \
    && python -c 'import ctypes; from PIL import features; assert ctypes.CDLL("libzstd.so.1").ZSTD_versionNumber() >= 10600; assert all(features.check(name) for name in ("freetype2", "littlecms2", "avif", "jpg", "webp", "xcb", "jpg_2000", "libtiff", "zlib"))' \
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
