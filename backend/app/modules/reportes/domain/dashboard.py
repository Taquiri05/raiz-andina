"""Reglas puras del dashboard del día (RF-21)."""
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal

LIMITE_PLATILLOS_TOP = 5
# El ingreso estimado suma solo pedidos con pago confirmado y no cancelados.
ESTADO_PAGO_CONFIRMADO = "CONFIRMADO"
ESTADO_CANCELADO = "CANCELADO"
ESTADO_RESERVA_CANCELADA = "cancelada"


@dataclass(frozen=True, slots=True)
class RangoDelDia:
    """Intervalo cerrado [00:00:00, 23:59:59.999999] de un día de Lima."""

    inicio: datetime
    fin: datetime


def rango_del_dia(hoy: date) -> RangoDelDia:
    return RangoDelDia(datetime.combine(hoy, time.min), datetime.combine(hoy, time.max))


@dataclass(frozen=True, slots=True)
class PlatilloTop:
    nombre: str
    total_pedido: int


@dataclass(frozen=True, slots=True)
class ResumenDelDia:
    reservas_hoy: int
    pedidos_hoy: int
    ingresos_estimados: Decimal
    platillos_top: tuple[PlatilloTop, ...]

    def a_dict(self) -> dict:
        """Contrato histórico de GET /api/admin/dashboard (no cambia)."""
        return {
            "reservas_hoy": self.reservas_hoy,
            "pedidos_hoy": self.pedidos_hoy,
            "ingresos_estimados": float(self.ingresos_estimados or 0),
            "platillos_top": [
                {"nombre": p.nombre, "total_pedido": int(p.total_pedido)} for p in self.platillos_top
            ],
        }
