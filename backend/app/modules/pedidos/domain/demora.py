"""Reglas puras de la alerta de pedido demorado (RF-PED-11, RF-NOT-05, HU-25)."""
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.core.domain import DomainEvent, InvariantViolation

UMBRAL_POR_DEFECTO_MIN = 15
ESTADOS_ALERTABLES = ("RECIBIDO", "EN_PREPARACION", "LISTO")
EVENTO_PEDIDO_DEMORADO = "pedido_demorado"


@dataclass(frozen=True, slots=True)
class PedidoEnCurso:
    """Vista mínima de un pedido pagado que aún no llega a un estado final."""

    id: int
    codigo: str
    sede_id: int
    estado: str
    estado_cambiado_at: datetime
    pagado_at: datetime | None = None


def normalizar_umbral(valor: object) -> int:
    """Convierte el parámetro configurable en minutos; un valor inválido usa el defecto."""
    try:
        minutos = int(str(valor).strip())
    except (TypeError, ValueError):
        return UMBRAL_POR_DEFECTO_MIN
    return minutos if minutos > 0 else UMBRAL_POR_DEFECTO_MIN


def es_alertable(estado: str) -> bool:
    """Los estados finales (ENTREGADO, CANCELADO) nunca generan alerta."""
    return estado in ESTADOS_ALERTABLES


def instante_de_referencia(pedido: PedidoEnCurso, ahora: datetime) -> datetime:
    """Desde cuándo corre la espera.

    Un pedido pagado tarde no debe alertar por el tiempo previo al pago, así
    que se toma el más reciente entre el último cambio de estado y el pago.
    Una marca de pago posterior a `ahora` se ignora: no puede ser cierta.
    """
    referencia = pedido.estado_cambiado_at
    if pedido.pagado_at is not None and referencia < pedido.pagado_at <= ahora:
        return pedido.pagado_at
    return referencia


def minutos_de_demora(pedido: PedidoEnCurso, ahora: datetime) -> int:
    transcurrido = ahora - instante_de_referencia(pedido, ahora)
    return max(0, int(transcurrido.total_seconds() // 60))


def esta_demorado(pedido: PedidoEnCurso, ahora: datetime, umbral_min: int) -> bool:
    """Verdadero cuando la espera supera estrictamente el umbral."""
    if not es_alertable(pedido.estado):
        return False
    return ahora - instante_de_referencia(pedido, ahora) > timedelta(minutes=umbral_min)


def evento_pedido_demorado(
    *, pedido: PedidoEnCurso, umbral_min: int, demora_min: int, alertado_at: datetime
) -> DomainEvent:
    """Hecho que se publica solo después de persistir la alerta."""
    if not es_alertable(pedido.estado):
        raise InvariantViolation("Un pedido en estado final no puede estar demorado.")
    return DomainEvent(
        EVENTO_PEDIDO_DEMORADO,
        {
            "pedido_id": pedido.id,
            "codigo": pedido.codigo,
            "sede_id": pedido.sede_id,
            "estado": pedido.estado,
            "umbral_min": umbral_min,
            "demora_min": demora_min,
            "alertado_at": alertado_at.isoformat(),
        },
    )
