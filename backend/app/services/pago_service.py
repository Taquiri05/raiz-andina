"""Fachada compatible del módulo Pagos.

Los casos de uso, repositorios y adaptadores viven en
``app.modules.pagos``. Se mantiene este módulo temporalmente para no romper
rutas, jobs ni pruebas heredadas que todavía lo importan.
"""
from datetime import datetime
from typing import Any, Callable

from app.modules.pagos.application.confirmation import ConfirmarPagoVerificado
from app.modules.pagos.application.service import ErrorCasoUsoPago
from app.modules.pagos.workflow_bootstrap import crear_servicio_pagos
from app.utils.exceptions import ServiceError
from app.core.domain.tiempo import ahora_columna


def _delegar(operacion: Callable[..., dict], *args: Any, **kwargs: Any) -> dict:
    """Convierte errores de aplicación al contrato histórico de servicios."""
    try:
        return operacion(*args, **kwargs)
    except ErrorCasoUsoPago as error:
        raise ServiceError(error.mensaje, error.status_code, campo=error.campo, codigo=error.codigo) from error


def obtener_pasarela_pago():
    """Compatibilidad para tests y consumidores de la antigua fachada."""
    return crear_servicio_pagos().gateway_provider()


def crear_intento_pago(
    pedido_id: int, datos: dict, usuario_id: int | None = None, token_seguimiento: str | None = None
) -> dict:
    """Delega la creación al caso de uso modular."""
    servicio = crear_servicio_pagos()
    return _delegar(servicio.crear_intento_pago, pedido_id, datos, usuario_id, token_seguimiento)


def procesar_webhook_mercadopago(payload: dict, headers=None, data_id_consulta: str | None = None) -> dict:
    """Delega la verificación idempotente al caso de uso modular."""
    servicio = crear_servicio_pagos()
    return _delegar(servicio.procesar_webhook_mercadopago, payload, headers, data_id_consulta)


def conciliar_pagos_pendientes() -> dict:
    """Punto compatible para el job periódico de conciliación."""
    servicio = crear_servicio_pagos()
    return _delegar(servicio.conciliar_pagos_pendientes)


def _aplicar_estado_pago_verificado(mp_payment_id: str, verificacion: dict) -> dict:
    """Ruta única para webhook y conciliación, conservada por compatibilidad."""
    servicio = crear_servicio_pagos()
    return ConfirmarPagoVerificado(servicio.uow_factory, servicio.clock).ejecutar(
        mp_payment_id, verificacion
    )


def _reclamar_pago_para_conciliacion(pago_id: int, limite) -> str | tuple[str, int] | None:
    """Compatibilidad para la prueba de carrera webhook + conciliador."""
    return crear_servicio_pagos().reclamar_pago_para_conciliacion(pago_id, limite)


def _registrar_resultado_no_verificable(pago_id: int, codigo_error: str) -> None:
    """Compatibilidad para consumidores internos heredados."""
    crear_servicio_pagos().registrar_resultado_no_verificable(pago_id, codigo_error)


def _confirmar_pago(pago) -> dict | None:
    """Compatibilidad de bajo nivel para un consumidor de prueba heredado.

    La confirmación real entra por ``_aplicar_estado_pago_verificado`` y por
    tanto siempre usa UoW. Este auxiliar no abre transacciones ni se usa en
    la aplicación; conserva la semántica idempotente del import privado.
    """
    if pago.estado == "CONFIRMADO":
        return None

    ahora = ahora_columna()
    pago.estado = "CONFIRMADO"
    pago.confirmado_at = ahora
    pedido = pago.pedido
    pedido.estado_pago = "CONFIRMADO"
    pedido.pagado_at = ahora
    return {
        "pago_id": pago.id,
        "pedido_id": pedido.id,
        "codigo": pedido.codigo,
        "sede_id": pedido.sede_id,
        "estado": pedido.estado,
        "estado_pago": pedido.estado_pago,
    }
