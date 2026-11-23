"""Fachada temporal compatible del gateway de Notificaciones.

Los handlers, autorización y adaptador Socket.IO viven en
``app.modules.notificaciones``. Se conserva este nombre para imports y mocks
heredados mientras los módulos restantes terminan su migración.
"""
from app.extensions import socketio
from app.modules.notificaciones.bootstrap import registrar_eventos

__all__ = ("registrar_eventos", "socketio")
