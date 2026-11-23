"""Job periódico: cancela pedidos con pago pendiente vencido.

RN-03 / HU-19 CA4: un pedido sin pago confirmado en `pedido_pago_expira_min`
minutos (Parametro, sembrado en el Paso 1 con 30) se cancela automáticamente.
Se apoya en el índice `pedidos(estado_pago, created_at)` de database.md §3.4
para que el filtro sea barato incluso con muchos pedidos históricos.

`cancelar_pedidos_pago_vencido()` asume un contexto de aplicación activo (lo
crea `ejecutar_cancelacion_automatica`, el punto de entrada para RQ
Scheduler; las pruebas la llaman dentro de su propio `app.app_context()`).
"""
import logging
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import lazyload

from app.core.events import publish
from app.extensions import db
from app.models.pago import Pago
from app.models.parametro import Parametro
from app.models.pedido import Pedido
from app.models.pedido_historial_estado import PedidoHistorialEstado
from app.core.domain.tiempo import ahora_columna

logger = logging.getLogger(__name__)
MOTIVO_CANCELACION = "Pago no confirmado en el tiempo límite"


def cancelar_pedidos_pago_vencido() -> int:
    """
    Cancela los pedidos con `estado_pago=PENDIENTE` creados hace más de `pedido_pago_expira_min` minutos. Retorna
    cuántos se cancelaron.

    V18: UN pedido por transacción (no en lote). Se ubican los candidatos sin bloquear; por cada uno se bloquea
    primero su pago PENDIENTE (si existe) y luego el pedido (orden único pago → pedido) y se REVALIDA bajo bloqueo
    que sigue sin pagar. Así, si la aprobación gana, el pedido sigue vivo; si gana la expiración, la aprobación
    entra por la ruta del pago tardío. Después del commit se publica el aviso y se pide a Mercado Pago que anule los
    pagos pendientes (best-effort, sin ningún bloqueo tomado).
    """
    minutos = int(Parametro.get_valor("pedido_pago_expira_min", "30"))
    limite = ahora_columna() - timedelta(minutes=minutos)

    candidatos = [
        pedido_id
        for (pedido_id,) in db.session.query(Pedido.id)
        .filter(
            Pedido.estado_pago == "PENDIENTE",
            Pedido.estado != "CANCELADO",
            # RN-03: los pedidos en mesa se pagan al cerrar la cuenta.
            Pedido.modalidad != "EN_MESA",
            Pedido.created_at < limite,
        )
        .order_by(Pedido.id)
        .all()
    ]
    db.session.rollback()  # cierra la lectura: cada pedido va en su propia transacción

    cancelados = 0
    for pedido_id in candidatos:
        aviso = _cancelar_si_sigue_vencido(pedido_id, limite)
        if aviso is None:
            continue
        cancelados += 1
        publish("pedido_vencido_cancelado", aviso)
        anular_pagos_pendientes_best_effort(pedido_id)
    return cancelados


def _cancelar_si_sigue_vencido(pedido_id: int, limite) -> dict | None:
    """Una transacción por pedido: pago PENDIENTE primero, pedido después, revalidación y cancelación."""
    db.session.execute(
        select(Pago.id).where(Pago.pedido_id == pedido_id, Pago.estado == "PENDIENTE").order_by(Pago.id).with_for_update()
    ).all()
    pedido = db.session.execute(
        select(Pedido)
        .options(lazyload(Pedido.detalles))
        .where(Pedido.id == pedido_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if (
        pedido is None
        or pedido.estado_pago != "PENDIENTE"
        or pedido.estado == "CANCELADO"
        or pedido.modalidad == "EN_MESA"
        or pedido.created_at >= limite
    ):
        db.session.rollback()  # la aprobación ganó (o algo cambió): el pedido sigue vivo
        return None

    ahora = ahora_columna()
    estado_anterior = pedido.estado
    pedido.estado = "CANCELADO"
    pedido.cancelado_motivo = MOTIVO_CANCELACION
    pedido.estado_cambiado_at = ahora
    db.session.add(
        PedidoHistorialEstado(
            pedido_id=pedido.id, estado_anterior=estado_anterior, estado_nuevo="CANCELADO", usuario_id=None
        )
    )
    aviso = {
        "pedido_id": pedido.id,
        "codigo": pedido.codigo,
        "estado": "CANCELADO",
        "estado_pago": pedido.estado_pago,
    }
    db.session.commit()
    return aviso


def anular_pagos_pendientes_best_effort(pedido_id: int) -> None:
    """Pide a Mercado Pago anular los pagos pendientes del pedido, DESPUÉS del commit y sin bloqueos. Nunca lanza."""
    try:
        from app.modules.pagos.anulacion_bootstrap import crear_anulador_pagos_pendientes

        crear_anulador_pagos_pendientes().ejecutar(pedido_id)
    except Exception as error:  # noqa: BLE001 - jamás impide la cancelación
        logger.warning("No se pudo intentar la anulación en origen del pedido %s (%s)", pedido_id, error.__class__.__name__)


def ejecutar_cancelacion_automatica() -> int:
    """Punto de entrada para RQ Scheduler: crea su propio contexto de app."""
    import os

    from app import create_app

    app = create_app(os.getenv("FLASK_ENV", "production"))
    with app.app_context():
        return cancelar_pedidos_pago_vencido()
