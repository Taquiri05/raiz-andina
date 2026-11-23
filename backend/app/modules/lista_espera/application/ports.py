"""Puertos de la lista de espera: persistencia propia y consulta de Reservas."""
from datetime import date, time
from typing import Any, ContextManager, Protocol


class RepositorioListaEspera(Protocol):
    """Persistencia de la lista de espera. Cada entrada es un dict (ver `ListaEspera`)."""

    def transaccion(self) -> ContextManager[None]:
        """Una transacción: confirma al salir y deshace si hay una excepción."""

    def obtener_sede(self, sede_id: int, *, bloquear: bool = False) -> dict | None:
        """{'id', 'activa'}; con `bloquear` toma la fila de la sede con FOR UPDATE (primer bloqueo)."""

    def obtener_parametro(self, clave: str, defecto: str) -> str: ...

    def obtener_perfil(self, usuario_id: int) -> dict | None:
        """{'nombre', 'telefono'} del cliente registrado."""

    def crear(self, datos: dict) -> dict: ...

    def obtener(self, entrada_id: int, *, bloquear: bool = False) -> dict | None: ...

    def listar_activas_de_usuario(self, usuario_id: int) -> list[dict]: ...

    def listar(self, sede_id: int, fecha: date, estado: str, *, bloquear: bool = False) -> list[dict]: ...

    def listar_notificadas_de_identidad(
        self, sede_id: int, fecha: date, usuario_id: int | None, contacto: str | None
    ) -> list[dict]:
        """NOTIFICADO de esa identidad en la sede y fecha, con FOR UPDATE."""

    def contar_activas(self, usuario_id: int | None, contacto: str | None) -> int: ...

    def existe_duplicada(
        self, usuario_id: int | None, contacto: str | None, sede_id: int, fecha: date, hora: time
    ) -> bool: ...

    def cambiar_estado(self, entrada_id: int, estado: str, notificado_at=None) -> None: ...

    def sedes_con_entradas_activas(self) -> list[int]: ...

    def fechas_con_esperando(self, sede_id: int, desde: date) -> list[date]: ...

    def listar_vencidas(self, sede_id: int) -> list[dict]:
        """Entradas ESPERANDO o NOTIFICADO de la sede (FOR UPDATE) para evaluar su vencimiento."""


class ConsultaReservas(Protocol):
    """Único acceso de la lista de espera a Reservas: reutiliza su lógica de disponibilidad."""

    def contar_mesas_disponibles(
        self, sede_id: int, fecha: date, hora: time, num_personas: int, tipo_ocasion: str
    ) -> int: ...

    def existe_mesa_adecuada(self, sede_id: int, num_personas: int, tipo_ocasion: str) -> bool: ...

    def bloqueo_minutos(self) -> int: ...

    def anticipacion_minutos(self) -> int: ...

    def validar_horario(self, sede_id: int, hora: time) -> None:
        """Lanza ErrorListaEspera FUERA_DE_HORARIO (mismo texto que reservar)."""

    def validar_anticipacion(self, fecha: date, hora: time) -> None:
        """Lanza ErrorListaEspera ANTICIPACION_INSUFICIENTE (mismo texto que reservar)."""


Publicador = Any  # Callable[[str, dict], None]; se invoca solo después de confirmar la transacción
