"""Puertos de salida de Fidelización.

Los repositorios devuelven diccionarios simples y comparten la transacción de
la unidad de trabajo; ninguno confirma por su cuenta.
"""
from datetime import datetime
from decimal import Decimal
from typing import Any, Callable, Protocol, Self

from app.core.application import AfterCommitEvents


class RepositorioCuentasFidelizacion(Protocol):
    def obtener_o_crear(self, usuario_id: int, ahora: datetime) -> dict[str, Any]:
        """Devuelve la cuenta bloqueada (FOR UPDATE), creándola si el cliente no tiene."""

    def lectura(self, usuario_id: int) -> dict[str, Any] | None: ...

    def guardar(
        self, usuario_id: int, saldo: int, puntos_12_meses: int, nivel: str, nivel_cambio_at: datetime | None
    ) -> None: ...

    def ids(self) -> list[int]: ...


class RepositorioMovimientosPuntos(Protocol):
    def registrar_si_nuevo(
        self,
        usuario_id: int,
        tipo: str,
        puntos: int,
        ahora: datetime,
        *,
        pedido_id: int | None = None,
        cupon_id: int | None = None,
        descripcion: str | None = None,
    ) -> bool:
        """Inserta en un savepoint; False si ya existía (UNIQUE pedido_id + tipo)."""

    def obtener_de_pedido(self, pedido_id: int, tipo: str) -> dict[str, Any] | None: ...

    def listar(self, usuario_id: int, pagina: int, por_pagina: int) -> dict[str, Any]: ...

    def puntos_netos_desde(self, usuario_id: int, desde: datetime) -> int:
        """Suma de GANADO y REVERTIDO desde `desde` (base del nivel, RN-09)."""


class RepositorioCatalogo(Protocol):
    def listar(self, solo_activos: bool) -> list[dict[str, Any]]: ...

    def obtener(self, catalogo_id: int) -> dict[str, Any] | None: ...

    def crear(self, datos: dict[str, Any]) -> dict[str, Any]: ...

    def actualizar(self, catalogo_id: int, datos: dict[str, Any]) -> dict[str, Any] | None: ...


class RepositorioCupones(Protocol):
    def existe_codigo(self, codigo: str) -> bool: ...

    def crear(
        self, usuario_id: int, catalogo_id: int, codigo: str, vence_at: datetime, ahora: datetime
    ) -> dict[str, Any]: ...

    def por_codigo(self, codigo: str) -> dict[str, Any] | None:
        """Incluye los datos de descuento del catálogo."""

    def por_id(self, cupon_id: int) -> dict[str, Any] | None: ...

    def listar(self, usuario_id: int, estado: str | None) -> list[dict[str, Any]]: ...

    def marcar_usado(self, cupon_id: int) -> bool:
        """UPDATE condicionado a DISPONIBLE; False si otro proceso lo usó antes."""

    def cambiar_estado(self, cupon_id: int, estado: str) -> None: ...

    def vencer_los_expirados(self, ahora: datetime) -> int: ...


class PuertoPedidos(Protocol):
    def obtener_para_puntos(self, pedido_id: int) -> dict[str, Any] | None:
        """{id, usuario_id, total, modalidad, estado, cupon_id}"""

    def liberar_cupon(self, pedido_id: int) -> None:
        """Anula `pedidos.cupon_id` (único) para poder reutilizar un cupón devuelto."""


class PuertoParametros(Protocol):
    def todos(self) -> dict[str, str]: ...

    def guardar(self, valores: dict[str, str]) -> None:
        """Actualiza (o crea) parámetros globales."""


class FidelizacionUnitOfWork(Protocol):
    cuentas: RepositorioCuentasFidelizacion
    movimientos: RepositorioMovimientosPuntos
    catalogo: RepositorioCatalogo
    cupones: RepositorioCupones
    pedidos: PuertoPedidos
    parametros: PuertoParametros
    events: AfterCommitEvents

    def __enter__(self) -> Self: ...
    def __exit__(self, exc_type, exc_value, traceback) -> bool | None: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...


FidelizacionUowFactory = Callable[[], FidelizacionUnitOfWork]
Monto = Decimal
