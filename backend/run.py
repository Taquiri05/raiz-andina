"""Punto de entrada de la aplicación Flask."""
import os

from app import create_app
from app.core.infrastructure.config_obligatoria import ConfiguracionIncompleta
from app.extensions import socketio
from config import config

entorno = os.getenv("FLASK_ENV", "development")
if entorno not in config:
    raise ConfiguracionIncompleta("FLASK_ENV debe ser development, testing o production.")
if __name__ == "__main__" and entorno == "production":
    raise ConfiguracionIncompleta("En producción inicia run:app con Gunicorn y FLASK_ENV=production.")

app = create_app(entorno)

if __name__ == "__main__":
    # socketio.run en vez de app.run: sirve los eventos en tiempo real de
    # pedidos (RF-PED-05) además del HTTP normal. gunicorn (Procfile, prod)
    # sigue sirviendo `app` directamente vía WSGI estándar.
    socketio.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 5000)))
