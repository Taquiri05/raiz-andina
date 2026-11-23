"""Reglas puras de la atención en mesa (ADR-13, RN-17 a RN-24)."""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from app.core.domain import DomainEvent

ROL_MOZO = "MOZO"
ROL_ADMIN_SEDE = "ADMIN_SEDE"
VENTANA_AVISO_RESERVA_MIN = 90
METODOS_COBRO = ("EFECTIVO", "TARJETA")
ESTADOS_PEDIDO_FINALES = ("ENTREGADO", "CANCELADO")

# Códigos estables para que el frontend distinga los distintos 409.
MESA_CON_CUENTA = "mesa_con_cuenta_abierta"
RESERVA_PENDIENTE = "reserva_asistio_pendiente"
AVISO_RESERVA = "aviso_reserva_proxima"


class ErrorAtencionMesa(Exception):
    """Error de caso de uso traducible por la capa de presentación."""

    def __init__(
        self,
        mensaje: str,
        status_code: int,
        *,
        campo: str | None = None,
        codigo: str | None = None,
        datos: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.status_code = status_code
        self.campo = campo
        self.codigo = codigo
        self.datos = datos or {}


@dataclass(frozen=True, slots=True)
class Actor:
    """Identidad mínima validada que ejecuta un caso de uso."""

    id: int
    rol: str
    sede_id: int | None


def exigir_mozo(actor: Actor) -> int:
    """Solo un Mozo con sede opera cuentas y pedidos en mesa (RN-24)."""
    if actor.rol != ROL_MOZO or actor.sede_id is None:
        raise ErrorAtencionMesa("Acceso denegado", 403)
    return actor.sede_id


def exigir_personal_de_sala(actor: Actor) -> None:
    """Mozo o Administrador de Sede (con sede) pueden consultar y liberar mesas."""
    if actor.rol not in (ROL_MOZO, ROL_ADMIN_SEDE) or actor.sede_id is None:
        raise ErrorAtencionMesa("Acceso denegado", 403)


def exigir_misma_sede(actor: Actor, sede_id_recurso: int | None) -> None:
    """Un recurso de otra sede no se revela: se responde como inexistente."""
    if actor.sede_id != sede_id_recurso:
        raise ErrorAtencionMesa("Recurso no encontrado.", 404)


def exigir_dueno_de_la_cuenta(actor: Actor, mozo_id: int) -> None:
    """Solo el Mozo que abrió la cuenta la opera (arquitectura §6, relevo pendiente)."""
    if actor.id != mozo_id:
        raise ErrorAtencionMesa("Solo el mozo que abrió la cuenta puede operarla.", 403)


def validar_metodo_de_cobro(metodo: str | None) -> str:
    if metodo not in METODOS_COBRO:
        raise ErrorAtencionMesa(
            "El cobro presencial admite EFECTIVO o TARJETA.", 400, campo="metodo"
        )
    return metodo


def total_de_cuenta(pedidos: list[dict[str, Any]]) -> Decimal:
    """Suma de los pedidos no cancelados (RN-18)."""
    total = Decimal("0.00")
    for pedido in pedidos:
        if pedido["estado"] != "CANCELADO":
            total += Decimal(str(pedido["total"]))
    return total.quantize(Decimal("0.01"))


def pedidos_que_impiden_cerrar(pedidos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """HU-56 CA4: no se cierra con pedidos aún sin entregar."""
    return [p for p in pedidos if p["estado"] not in ESTADOS_PEDIDO_FINALES]


def puede_cancelar_pedido(estado: str) -> bool:
    """RF-MES-11: solo mientras está en Recibido."""
    return estado == "RECIBIDO"


def estado_mesa_esperado(
    *,
    cuenta_abierta: bool,
    reserva_asistio_vigente: bool,
    reserva_proxima: bool,
) -> str:
    """Estado que debe mostrar una mesa (RN-20); la verdad está en cuentas y reservas."""
    if cuenta_abierta or reserva_asistio_vigente:
        return "OCUPADA"
    if reserva_proxima:
        return "RESERVADA"
    return "LIBRE"


def fin_de_reserva(fecha: date, hora: time, duracion_min: int) -> datetime:
    """Hora de fin de una reserva: su hora más la duración estándar (RN-20)."""
    return datetime.combine(fecha, hora) + timedelta(minutes=duracion_min)


def reserva_en_ventana(reserva: dict[str, Any], ahora: datetime, ventana_min: int) -> bool:
    """Reserva confirmada que empieza dentro de la ventana de aviso (RN-21).

    Una confirmada que ya debió empezar sigue contando mientras no se cancele
    como No-show, porque su mesa todavía se espera.
    """
    inicio = datetime.combine(reserva["fecha"], reserva["hora"])
    return reserva["estado"] == "confirmada" and inicio <= ahora + timedelta(minutes=ventana_min)


def evento_mesa_estado(sede_id: int, mesa_id: int, numero: int, estado: str) -> DomainEvent:
    return DomainEvent(
        "mesa_estado_cambiado",
        {"sede_id": sede_id, "mesa_id": mesa_id, "numero": numero, "estado": estado},
    )


def evento_cuenta_abierta(cuenta: dict[str, Any]) -> DomainEvent:
    return DomainEvent(
        "cuenta_abierta",
        {
            "cuenta_id": cuenta["id"],
            "sede_id": cuenta["sede_id"],
            "mesa_id": cuenta["mesa_id"],
            "mozo_id": cuenta["mozo_id"],
        },
    )


def evento_cuenta_cerrada(
    cuenta: dict[str, Any], pedido_ids: list[int], metodo: str, total: Decimal
) -> DomainEvent:
    """Fidelización lo consumirá más adelante (RN-08, RN-23); aquí solo se publica."""
    return DomainEvent(
        "cuenta_cerrada",
        {
            "cuenta_id": cuenta["id"],
            "sede_id": cuenta["sede_id"],
            "mesa_id": cuenta["mesa_id"],
            "mozo_id": cuenta["mozo_id"],
            "pedido_ids": list(pedido_ids),
            "metodo": metodo,
            "total": str(total),
            "usuario_id": None,
        },
    )
