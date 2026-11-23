"""Puertos de salida de Atención en mesa.

Los repositorios devuelven diccionarios simples; así la aplicación no conoce
modelos ORM y puede probarse con fakes. Todos comparten la transacción de la
unidad de trabajo y ninguno confirma por su cuenta.
"""
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Callable, Protocol, Self

from app.core.application import AfterCommitEvents


class RepositorioMesas(Protocol):
    def listar(self, sede_id: int) -> list[dict[str, Any]]: ...

    def obtener(self, mesa_id: int, *, bloquear: bool = False) -> dict[str, Any] | None:
        """Con `bloquear` aplica SELECT ... FOR UPDATE sobre la fila de la mesa."""

    def cambiar_estado(self, mesa_id: int, estado: str) -> None: ...

    def ids_activas(self) -> list[int]: ...


class RepositorioCuentas(Protocol):
    def abierta_de_mesa(self, mesa_id: int) -> dict[str, Any] | None: ...

    def de_reserva(self, reserva_id: int) -> dict[str, Any] | None: ...

    def crear(
        self, sede_id: int, mesa_id: int, mozo_id: int, reserva_id: int | None, ahora: datetime
    ) -> dict[str, Any]:
        """Debe lanzar ErrorAtencionMesa 409 si el índice único rechaza la fila."""

    def obtener(self, cuenta_id: int, *, bloquear: bool = False) -> dict[str, Any] | None: ...

    def listar(
        self, sede_id: int, estado: str | None, mozo_id: int | None
    ) -> list[dict[str, Any]]: ...

    def guardar_total(self, cuenta_id: int, total: Decimal) -> None: ...

    def cerrar(self, cuenta_id: int, total: Decimal, ahora: datetime) -> None: ...

    def mesas_con_cuenta_abierta(self) -> set[int]: ...


class RepositorioReservasMesa(Protocol):
    def vigentes_de_mesa(self, mesa_id: int, hoy: date) -> list[dict[str, Any]]:
        """Reservas confirmadas o asistio de la mesa para `hoy`."""

    def obtener(self, reserva_id: int) -> dict[str, Any] | None: ...

    def vigentes_de_hoy(self, hoy: date) -> list[dict[str, Any]]: ...

    def completar(self, reserva_id: int) -> None: ...


class RepositorioPedidosMesa(Protocol):
    def crear_en_mesa(
        self, cuenta: dict[str, Any], items: list[dict[str, Any]], notas: str | None, ahora: datetime
    ) -> dict[str, Any]:
        """Valida el carrito contra la carta de la sede y congela los precios."""

    def obtener(self, pedido_id: int, *, bloquear: bool = False) -> dict[str, Any] | None: ...

    def de_cuenta(self, cuenta_id: int) -> list[dict[str, Any]]: ...

    def marcar_enviado(self, pedido_id: int, ahora: datetime, actor_id: int) -> None: ...

    def marcar_cancelado(
        self, pedido_id: int, motivo: str, actor_id: int, ahora: datetime
    ) -> None: ...

    def marcar_pagado(self, pedido_id: int, ahora: datetime) -> None: ...


class PuertoInventario(Protocol):
    def descontar(self, pedido_id: int) -> dict[str, Any]:
        """{'aplicado': bool, 'sin_stock': bool, 'faltantes': [...], 'stock_bajo': [...]}"""

    def revertir(self, pedido_id: int, actor_id: int) -> None: ...


class PuertoPagos(Protocol):
    def registrar_cobro_presencial(
        self, pedido_id: int, cuenta_id: int, monto: Decimal, metodo: str, ahora: datetime
    ) -> int: ...


class PuertoParametros(Protocol):
    def obtener(self, clave: str, defecto: str) -> str: ...


class AtencionMesaUnitOfWork(Protocol):
    mesas: RepositorioMesas
    cuentas: RepositorioCuentas
    reservas: RepositorioReservasMesa
    pedidos: RepositorioPedidosMesa
    inventario: PuertoInventario
    pagos: PuertoPagos
    parametros: PuertoParametros
    events: AfterCommitEvents

    def __enter__(self) -> Self: ...
    def __exit__(self, exc_type, exc_value, traceback) -> bool | None: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...


AtencionMesaUowFactory = Callable[[], AtencionMesaUnitOfWork]
Auditar = Callable[..., None]
