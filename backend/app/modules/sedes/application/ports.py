"""Puertos del módulo Sedes."""
from typing import Any, Protocol


class RepositorioSedes(Protocol):
    def listar_activas(self) -> list[dict]: ...

    def listar_todas(self) -> list[dict]: ...

    def existe_nombre(self, nombre: str, excluir_id: int | None = None) -> bool: ...

    def crear_sede(self, datos: dict) -> dict: ...

    def obtener_sede(self, sede_id: int) -> dict | None: ...

    def actualizar_sede(self, sede_id: int, datos: dict) -> tuple[dict, dict]: ...

    def cambiar_estado_sede(self, sede_id: int, activa: bool) -> tuple[dict, dict] | None: ...

    def listar_portadas(self, sede_id: int) -> list[dict] | None:
        """Fotos de la galería, ordenadas; None si la sede no existe."""

    def agregar_portada(self, sede_id: int, url: str, public_id: str | None, maximo: int) -> tuple[dict, dict] | None:
        """Agrega al final con la sede bloqueada. Devuelve (sede antes, sede después); None si ya hay `maximo` fotos."""

    def quitar_portada(self, sede_id: int, portada_id: int) -> tuple[dict, dict, str | None] | None:
        """Quita una foto y recompacta el orden. Devuelve (antes, después, public_id) o None si no es de esa sede."""

    def ordenar_portadas(self, sede_id: int, ids: list[int]) -> tuple[dict, dict] | None:
        """Fija el orden de TODAS las fotos; None si `ids` no coincide exactamente con las de la sede."""

    def obtener_configuracion(self, sede_id: int | None) -> dict: ...

    def guardar_configuracion(self, items: list[dict[str, str]], sede_id: int | None) -> None: ...

    def listar_parametros(self) -> list[dict]: ...

    def actualizar_parametro(self, parametro_id: int, valor: str) -> tuple[dict, dict] | None: ...

    def obtener_parametro(self, parametro_id: int) -> dict | None: ...

    def ultimas_modificaciones(self) -> dict: ...


class AlmacenamientoImagenes(Protocol):
    """Almacén de imágenes (Cloudinary). Valida tipo y tamaño antes de subir."""

    def subir_imagen(self, archivo: Any, carpeta: str) -> tuple[str, str]: ...

    def eliminar_imagen(self, public_id: str) -> None: ...


class AuditoriaSedes(Protocol):
    def __call__(
        self,
        actor_id: int | None,
        sede_id: int | None,
        accion: str,
        entidad: str,
        entidad_id: int | None,
        *,
        datos_antes: dict | None,
        datos_despues: dict | None,
    ) -> None: ...
