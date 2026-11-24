"""Punto de entrada de la aplicación Flask."""
import os

from app import create_app
from app.extensions import socketio

app = create_app(os.getenv("FLASK_ENV", "development"))

if __name__ == "__main__":
    # socketio.run en vez de app.run: sirve los eventos en tiempo real de
    # pedidos (RF-PED-05) además del HTTP normal. gunicorn (Procfile, prod)
    # sigue sirviendo `app` directamente vía WSGI estándar.
    socketio.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 5000)))
