"""Reembolso de pagos (HU-30, RF-PAG-06): reglas puras, sin Flask ni base de datos.

Reembolso TOTAL y solo de pagos en línea (canal ONLINE) con tarjeta o Yape (verificados en el sandbox de
Mercado Pago). Cualquier otro método —incluido PagoEfectivo, que no pudo probarse en sandbox— no admite
reembolso automático.
"""
import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from app.core.domain import DomainEvent

METODOS_REEMBOLSABLES = frozenset({"TARJETA", "YAPE"})
PREFIJO_PAGO_DE_PRUEBA = "dev-"
ORIGEN_ADMIN = "admin"
ORIGEN_CANCELACION_CLIENTE = "cancelacion_cliente"
ORIGEN_PAGO_TARDIO = "pago_tardio"
MAX_MOTIVO = 200
_NAMESPACE = uuid.NAMESPACE_URL


class ErrorReembolso(Exception):
    """Error de negocio del reembolso con código estable y estado HTTP sugerido."""

    def __init__(self, mensaje: str, status_code: int, codigo: str) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.status_code = status_code
        self.codigo = codigo


def pago_no_encontrado() -> ErrorReembolso:
    return ErrorReembolso("Pago no encontrado.", 404, "PAGO_NO_ENCONTRADO")


def metodo_no_reembolsable() -> ErrorReembolso:
    return ErrorReembolso(
        "Este pago no admite reembolso automático. Debe gestionarse directamente con el cliente.",
        422,
        "METODO_NO_REEMBOLSABLE",
    )


def ya_reembolsado() -> ErrorReembolso:
    return ErrorReembolso("Este pago ya fue reembolsado.", 409, "YA_REEMBOLSADO")


def pago_no_confirmado() -> ErrorReembolso:
    return ErrorReembolso("Solo se puede reembolsar un pago confirmado.", 409, "PAGO_NO_CONFIRMADO")


def reembolso_rechazado(detalle: str = "") -> ErrorReembolso:
    extra = f" ({detalle})" if detalle else ""
    return ErrorReembolso(f"Mercado Pago rechazó el reembolso{extra}.", 422, "REEMBOLSO_RECHAZADO")


def error_pasarela(detalle: str = "") -> ErrorReembolso:
    extra = f" ({detalle})" if detalle else ""
    return ErrorReembolso(
        f"No se pudo completar el reembolso con la pasarela de pago{extra}. No se hizo ningún cambio; inténtalo de nuevo.",
        502,
        "ERROR_PASARELA",
    )


def pago_de_prueba_en_produccion() -> ErrorReembolso:
    return ErrorReembolso(
        "Un pago de prueba no puede reembolsarse en producción.", 409, "PAGO_DE_PRUEBA_EN_PRODUCCION"
    )


def pedido_no_cancelado() -> ErrorReembolso:
    return ErrorReembolso(
        "La devolución manual solo aplica a un pago cobrado sobre un pedido cancelado.", 409, "PEDIDO_NO_CANCELADO"
    )


def reembolso_automatico_disponible() -> ErrorReembolso:
    return ErrorReembolso(
        "Este pago se reembolsa automáticamente; usa Reembolsar.", 422, "REEMBOLSO_AUTOMATICO_DISPONIBLE"
    )


def motivo_obligatorio() -> ErrorReembolso:
    return ErrorReembolso("Indica el motivo de la devolución manual.", 400, "MOTIVO_OBLIGATORIO")


def transicion_invalida(estado: str) -> ErrorReembolso:
    return ErrorReembolso(f"Transición de estado inválida: {estado} → CANCELADO.", 400, "TRANSICION_INVALIDA")


def pedido_no_cancelable() -> ErrorReembolso:
    # Mismo texto y estado que la cancelación existente del módulo de pedidos.
    return ErrorReembolso("Solo se puede cancelar un pedido en estado 'RECIBIDO'.", 422, "PEDIDO_NO_CANCELABLE")


def evaluar_elegibilidad(pago: dict[str, Any], modalidad_pedido: str) -> None:
    """El pago debe ser ONLINE, CONFIRMADO, de tarjeta o Yape, y su pedido no puede ser EN_MESA."""
    if pago["canal"] != "ONLINE" or modalidad_pedido == "EN_MESA":
        raise metodo_no_reembolsable()
    if pago["estado"] == "REEMBOLSADO":
        raise ya_reembolsado()
    if pago["estado"] != "CONFIRMADO":
        raise pago_no_confirmado()
    if pago["metodo"] not in METODOS_REEMBOLSABLES:
        raise metodo_no_reembolsable()


@dataclass(frozen=True)
class EfectoEnPedido:
    cancela: bool
    revierte_stock: bool
    devuelve_cupon: bool


def efecto_en_pedido(estado_pedido: str) -> EfectoEnPedido:
    """Excepción por reclamo del administrador (a RN-05, HU-24 CA3 y RN-06).

    RECIBIDO, EN_PREPARACION y LISTO se cancelan (el cupón vuelve por el evento de cancelación); el stock solo
    se revierte desde RECIBIDO (lo ya preparado no vuelve al inventario). ENTREGADO y CANCELADO no cambian
    de estado: solo el pago.
    """
    if estado_pedido == "RECIBIDO":
        return EfectoEnPedido(cancela=True, revierte_stock=True, devuelve_cupon=True)
    if estado_pedido in ("EN_PREPARACION", "LISTO"):
        return EfectoEnPedido(cancela=True, revierte_stock=False, devuelve_cupon=True)
    return EfectoEnPedido(cancela=False, revierte_stock=False, devuelve_cupon=False)


ESTADOS_ACTIVOS = ("RECIBIDO", "EN_PREPARACION", "LISTO")


def devolucion_manual_disponible(
    *, canal: str, estado_pago: str, metodo: str, estado_pedido: str, modalidad: str
) -> bool:
    """V18c (D1): ¿puede el administrador registrar la devolución manual de este pago?

    Pago ONLINE CONFIRMADO de un pedido que no es EN_MESA. Sobre un pedido CANCELADO vale cualquier método; sobre uno
    activo o ENTREGADO, solo un método NO reembolsable (tarjeta y Yape tienen su camino automático).
    """
    if canal != "ONLINE" or estado_pago != "CONFIRMADO" or modalidad == "EN_MESA":
        return False
    if estado_pedido == "CANCELADO":
        return True
    return estado_pedido in (*ESTADOS_ACTIVOS, "ENTREGADO") and metodo not in METODOS_REEMBOLSABLES


def clave_idempotencia(pago_id: int) -> str:
    """Determinista: la misma clave para el mismo pago, así un reintento no crea un segundo reembolso."""
    return str(uuid.uuid5(_NAMESPACE, f"raiz-andina:reembolso:pago:{pago_id}"))


def usa_pasarela_simulada(mp_payment_id: str | None, entorno: str) -> bool:
    """Los ids «dev-» solo se simulan fuera de producción; en producción son un error explícito."""
    if mp_payment_id and str(mp_payment_id).startswith(PREFIJO_PAGO_DE_PRUEBA):
        if entorno == "production":
            raise pago_de_prueba_en_produccion()
        return True
    return False


def enmascarar(identificador: Any) -> str:
    """Últimos 4 caracteres de un id de pago o reembolso (para auditoría, registros e informes)."""
    texto = "" if identificador is None else str(identificador)
    return "***" + texto[-4:] if texto else ""


def validar_motivo_obligatorio(motivo: Any) -> str:
    """Devolución manual: el motivo es obligatorio (1 a 200 caracteres)."""
    texto = validar_motivo(motivo)
    if not texto:
        raise motivo_obligatorio()
    return texto


def validar_motivo(motivo: Any) -> str | None:
    if motivo is None:
        return None
    if not isinstance(motivo, str) or len(motivo.strip()) > MAX_MOTIVO:
        raise ErrorReembolso(f"El motivo debe ser un texto de hasta {MAX_MOTIVO} caracteres.", 400, "MOTIVO_INVALIDO")
    return motivo.strip() or None


def evento_pago_tardio_detectado(
    *, pago_id: int, pedido_id: int, codigo: str, sede_id: int, monto: Decimal, metodo: str
) -> DomainEvent:
    """Un pago se aprobó DESPUÉS de que su pedido se canceló (V18): dispara el reembolso automático."""
    return DomainEvent(
        "pago_tardio_detectado",
        {"pago_id": pago_id, "pedido_id": pedido_id, "codigo": codigo, "sede_id": sede_id,
         "monto": float(monto), "metodo": metodo},
    )


def evento_pago_por_devolver(
    *, pago_id: int, pedido_id: int, codigo: str, sede_id: int, monto: Decimal, metodo: str, motivo: str
) -> DomainEvent:
    """Dinero cobrado sobre un pedido cancelado sin devolución automática posible: avisa al administrador."""
    return DomainEvent(
        "pago_por_devolver",
        {"pago_id": pago_id, "pedido_id": pedido_id, "codigo": codigo, "sede_id": sede_id,
         "monto": float(monto), "metodo": metodo, "motivo": motivo},
    )


def evento_pago_reembolsado(
    *, pago_id: int, pedido_id: int, codigo: str, sede_id: int, monto: Decimal, origen: str
) -> DomainEvent:
    """Contrato que espera Fidelización (`pedido_id`) más los datos del reembolso."""
    return DomainEvent(
        "pago_reembolsado",
        {
            "pago_id": pago_id,
            "pedido_id": pedido_id,
            "codigo": codigo,
            "sede_id": sede_id,
            "monto": float(monto),
            "origen": origen,
        },
    )
