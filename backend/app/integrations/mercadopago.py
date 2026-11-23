"""Fachada temporal del adaptador Mercado Pago.

El adaptador pertenece a la infraestructura de ``modules.pagos``. Se
reexporta aquí para que configuraciones existentes y pruebas que importan la
ruta histórica continúen funcionando durante la transición.
"""
from app.modules.pagos.infrastructure.mercadopago_gateway import *  # noqa: F403
from app.modules.pagos.infrastructure.mercadopago_gateway import (  # noqa: F401
    _access_token,
    _cuerpo_json,
    _get,
    _headers,
    _instrucciones_pago,
    _mensaje_error,
    _normalizar_pago,
    _parsear_firma,
    _post,
    _webhook_secret,
)
