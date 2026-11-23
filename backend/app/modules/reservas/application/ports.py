"""Puertos de aplicación del módulo Reservas."""
from datetime import date, datetime, time
from typing import ContextManager, Protocol


class RepositorioReservas(Protocol):
    def transaccion(self) -> ContextManager[None]: ...

    def obtener_parametro(self, clave: str, defecto: str) -> str: ...

    def sede_activa(self, sede_id: int) -> bool: ...

    def horario_sede(self, sede_id: int) -> tuple[time, time] | None:
        """Hora de apertura y de cierre de la sede (RN-12); None si no existe."""

    def listar_mesas(
        self, solo_activas: bool = True, sede_id: int | None = None
    ) -> list[dict]: ...

    def obtener_mesa(self, mesa_id: int, sede_id: int | None = None) -> dict | None: ...

    def existe_numero_mesa(
        self, numero: int, sede_id: int, excluir_id: int | None = None
    ) -> bool: ...

    def crear_mesa(self, datos: dict, sede_id: int) -> dict: ...

    def actualizar_mesa(
        self, mesa_id: int, datos: dict, sede_id: int | None = None
    ) -> dict | None: ...

    def cambiar_estado_mesa(
        self, mesa_id: int, activo: bool, sede_id: int | None = None
    ) -> bool: ...

    def listar_mesas_candidatas(
        self,
        sede_id: int,
        tipo_ocasion: str,
        capacidad_minima: int,
        *,
        bloquear: bool = False,
    ) -> list[dict]: ...

    def listar_reservas_activas(
        self, mesa_id: int, sede_id: int, fecha: date, *, bloquear: bool = False
    ) -> list[dict]: ...

    def existe_codigo(self, codigo: str) -> bool: ...

    def crear_reserva(self, datos: dict, mesa_id: int, codigo: str) -> dict: ...

    def listar_reservas(
        self,
        fecha: date | None = None,
        estado: str | None = None,
        sede_id: int | None = None,
    ) -> list[dict]: ...

    def mesa_en_uso(self, mesa_id: int) -> bool:
        """¿La mesa tiene una cuenta abierta o está ocupada ahora mismo?"""

    def reservas_futuras_de_mesa(self, mesa_id: int, desde: datetime) -> list[dict]:
        """Reservas pendientes o confirmadas de la mesa desde `desde` en adelante, la más próxima primero."""

    def listar_agenda(
        self,
        sede_id: int | None,
        desde: date | None,
        hasta: date | None,
        anteriores: bool,
        estado: str | None,
        busqueda: str | None,
        desplazamiento: int,
        limite: int,
    ) -> tuple[int, list[dict]]:
        """Total y página de reservas de una sede: próximas (fecha y hora ascendente, canceladas al final de su día) o anteriores."""

    def obtener_reserva(
        self, reserva_id: int, sede_id: int | None = None
    ) -> dict | None: ...

    def obtener_reserva_por_codigo(self, codigo: str) -> dict | None:
        """Incluye `usuario_id` y `seguimiento_token_hash` (None en reservas anteriores a Clean 6.73)."""

    def datos_para_aviso(self, reserva_id: int) -> dict | None:
        """id, sede_id, usuario_id, estado, fecha, hora y mesa_numero para avisar a los interesados."""

    def obtener_perfil_cliente(self, usuario_id: int) -> dict | None:
        """Nombre y teléfono del cliente registrado (para completar su reserva)."""

    def listar_reservas_de_usuario(
        self, usuario_id: int, pagina: int, por_pagina: int
    ) -> tuple[int, list[dict]]:
        """Total y página de las reservas del cliente, de la más reciente a la más antigua."""

    def actualizar_estado_reserva(
        self, reserva_id: int, estado: str, sede_id: int | None = None
    ) -> dict | None: ...

    def marcar_asistio(self, reserva_id: int, sede_id: int | None = None) -> dict | None:
        """Pasa la reserva a `asistio` y su mesa a OCUPADA en un solo commit."""

    def listar_sin_llegada(self, hasta_fecha: date) -> list[dict]:
        """Reservas pendientes o confirmadas con fecha <= `hasta_fecha`."""

    def cancelar_no_show(self, reserva_ids: list[int]) -> int:
        """Cancela en un commit las reservas indicadas que sigan sin llegada."""


class MarcadorConversion(Protocol):
    """Puerto de salida (HU-38): convierte la entrada de lista de espera de quien acaba de reservar.

    Se invoca dentro de la transacción de `crear_reserva`, después de bloquear la mesa.
    Devuelve los avisos a publicar tras el commit: [{'evento': str, 'datos': dict}].
    """

    def marcar_convertida(
        self,
        *,
        sede_id: int,
        fecha,
        hora,
        usuario_id: int | None,
        contacto: str | None,
        bloqueo_min: int,
    ) -> list[dict]: ...
