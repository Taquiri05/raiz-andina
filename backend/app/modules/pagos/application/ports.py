"""Puertos que necesitan los casos de uso de Pagos."""
from datetime import datetime
from decimal import Decimal
from typing import Any, Callable, Protocol, Self, runtime_checkable

from app.core.application import AfterCommitEvents, Clock


METODOS_NUEVOS_EN_LINEA = ("TARJETA", "YAPE")


# Identificadores de las marcas de crédito, débito y prepago ofrecidas en Perú.
_MARCAS_TARJETA = frozenset({"visa", "master", "amex", "diners", "debvisa", "debmaster"})


def error_token_pago(metodo: object, datos: object) -> str | None:
    """Impide que un intento nuevo salga con un medio de pago CIP."""
    if metodo not in METODOS_NUEVOS_EN_LINEA:
        return "Solo se admiten pagos en línea con tarjeta o Yape."
    if not isinstance(datos, dict) or not datos:
        return "token_pago es obligatorio para tarjeta o Yape (dato del SDK de Mercado Pago)."

    metodo_mp = datos.get("payment_method_id")
    if metodo == "TARJETA":
        if not isinstance(metodo_mp, str) or metodo_mp not in _MARCAS_TARJETA:
            return "El identificador de tarjeta no está admitido."
    elif isinstance(metodo_mp, str) and metodo_mp.strip().casefold() in ("pagoefectivo", "pagoefectivo_atm"):
        return "PagoEfectivo solo está disponible para tickets históricos."
    return None


class PagoGatewayError(Exception):
    """Fallo técnico o de proveedor al ejecutar una operación de cobro."""


class PagoGatewayNoConfigurada(PagoGatewayError):
    """La pasarela activa no tiene las credenciales necesarias."""


@runtime_checkable
class PagoGateway(Protocol):
    """Contrato independiente del proveedor de pago seleccionado."""

    def crear_pago(
        self,
        *,
        monto: Decimal,
        metodo: str,
        token_o_dato: dict | None,
        descripcion: str,
        referencia_externa: str,
        email: str,
        intento_id: int | None = None,
    ) -> dict[str, Any]: ...

    def consultar_pago(self, payment_id: str) -> dict[str, Any]: ...

    def verificar_webhook(
        self,
        *,
        x_signature: str | None,
        x_request_id: str | None,
        data_id: str,
    ) -> bool: ...


class PedidoDePago(Protocol):
    """Vista mínima del pedido que usa la confirmación."""

    id: int
    codigo: str
    sede_id: int
    estado: str
    estado_pago: str
    pagado_at: datetime | None


class PagoPendiente(Protocol):
    """Vista mínima de un intento persistido, libre del ORM concreto."""

    id: int
    estado: str
    confirmado_at: datetime | None
    codigo_error: str | None
    pedido: PedidoDePago


class RepositorioPagos(Protocol):
    """Operaciones persistentes requeridas al confirmar un pago."""

    def obtener_por_id_para_actualizar(self, pago_id: int) -> PagoPendiente | None:
        """Bloquea el intento reservado antes de vincular el ID de la pasarela."""

    def obtener_por_externo_para_actualizar(self, payment_id: str) -> PagoPendiente | None:
        """Obtiene y bloquea el intento identificado por el proveedor."""


class PagosUnitOfWork(Protocol):
    """Transacción del módulo Pagos y sus repositorios."""

    pagos: RepositorioPagos
    events: AfterCommitEvents

    def __enter__(self) -> Self:
        """Abre el ámbito transaccional."""

    def __exit__(self, exc_type, exc_value, traceback) -> bool | None:
        """Revierte cuando el caso de uso falla."""

    def commit(self) -> None:
        """Confirma y publica eventos después del commit."""

    def rollback(self) -> None:
        """Revierte cambios y descarta eventos."""


PagosUnitOfWorkFactory = Callable[[], PagosUnitOfWork]
