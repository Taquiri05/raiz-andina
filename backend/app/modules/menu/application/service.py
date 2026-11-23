"""Casos de uso del menú que dependen solo de puertos."""
from dataclasses import dataclass
from typing import Any

from .ports import OperacionesMenu


@dataclass(slots=True)
class MenuApplicationService:
    """Fachada de aplicación para preservar los contratos de Menú.

    La implementación SQLAlchemy, Redis y Cloudinary se arma en el composition
    root. Esta capa no importa Flask, ORM ni SDKs de proveedores.
    """

    operaciones: OperacionesMenu

    def listar_categorias_publicas(self, sede_id: int | None = None, consulta_publica=None) -> list[dict]:
        return self.operaciones.listar_categorias_publicas(sede_id, consulta_publica)

    def listar_categorias_admin(self, sede_id: int | None = None) -> list[dict]:
        return self.operaciones.listar_categorias_admin(sede_id)

    def crear_categoria(self, datos: dict, actor_id: int | None = None) -> dict:
        return self.operaciones.crear_categoria(datos, actor_id)

    def actualizar_categoria(self, categoria_id: int, datos: dict, sede_alcance: int | None = None, actor_id: int | None = None) -> dict:
        return self.operaciones.actualizar_categoria(categoria_id, datos, sede_alcance, actor_id)

    def ordenar_categorias(self, sede_id: int, ids: list[int], actor_id: int | None = None) -> list[dict]:
        return self.operaciones.ordenar_categorias(sede_id, ids, actor_id)

    def eliminar_categoria(self, categoria_id: int, sede_alcance: int | None = None, actor_id: int | None = None, mover_a: int | None = None) -> dict:
        return self.operaciones.eliminar_categoria(categoria_id, sede_alcance, actor_id, mover_a)

    def sembrar_categorias_iniciales(self, sede_id: int) -> int:
        return self.operaciones.sembrar_categorias_iniciales(sede_id)

    def listar_platillos(self, categoria_id: int | None = None, activo: bool | None = None, sede_id: int | None = None) -> list[dict]:
        return self.operaciones.listar_platillos(categoria_id, activo, sede_id)

    def crear_platillo(self, datos: dict, sede_id: int | None = None, actor_id: int | None = None) -> dict:
        return self.operaciones.crear_platillo(datos, sede_id, actor_id)

    def actualizar_platillo(self, platillo_id: int, datos: dict, sede_id: int | None = None, actor_id: int | None = None) -> dict:
        return self.operaciones.actualizar_platillo(platillo_id, datos, sede_id, actor_id)

    def cambiar_visibilidad_platillo(self, platillo_id: int, activo: bool, sede_id: int | None = None, actor_id: int | None = None) -> None:
        self.operaciones.cambiar_visibilidad_platillo(platillo_id, activo, sede_id, actor_id)

    def marcar_agotado_manual(self, platillo_id: int, agotado: bool, sede_id: int | None = None, actor_id: int | None = None) -> dict:
        return self.operaciones.marcar_agotado_manual(platillo_id, agotado, sede_id, actor_id)

    def subir_imagen_platillo(self, platillo_id: int, archivo: Any, sede_id: int | None = None, actor_id: int | None = None) -> dict:
        return self.operaciones.subir_imagen_platillo(platillo_id, archivo, sede_id, actor_id)

    def invalidar_cache_carta_sede(self, sede_id: int) -> None:
        self.operaciones.invalidar_cache_carta_sede(sede_id)

    def invalidar_cache_carta_todas_las_sedes(self) -> None:
        self.operaciones.invalidar_cache_carta_todas_las_sedes()

    def metricas_cache_carta(self) -> dict:
        return self.operaciones.metricas_cache_carta()
    def marcar_agotado_automatico(self, producto_id: int, agotado: bool, confirmar: bool = True) -> dict:
        """Puerto de colaboración para Inventario, sin acceso a tablas de Menú."""
        if confirmar:
            return self.operaciones.establecer_agotado_automatico(producto_id, agotado)
        return self.operaciones.establecer_agotado_automatico(producto_id, agotado, confirmar=False)
