FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN addgroup --system app && adduser --system --ingroup app app

COPY requirements.txt ./
RUN python -m pip install --upgrade pip && python -m pip install -r requirements.txt

COPY --chown=app:app . ./

USER app

EXPOSE 5000

# Flask-SocketIO usa threading + simple-websocket sobre gthread. Se mantiene
# un worker por contenedor: Gunicorn no garantiza afinidad Socket.IO entre sus
# workers. La concurrencia es de 8 hilos y el escalado es horizontal mediante
# réplicas coordinadas por Redis (SOCKETIO_MESSAGE_QUEUE).
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--worker-class", "gthread", "--workers", "1", "--threads", "8", "run:app"]
