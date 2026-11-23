"""Casos de uso administrativos de Inventario."""
from dataclasses import dataclass
from typing import Any

from app.modules.inventario.domain import MAX_DIAS_RANGO

from .ports import OperacionesInventario


class ErrorCasoUsoInventario(Exception):
    """Error de aplicación que presentación traduce a HTTP en español."""

    def __init__(self, mensaje: str, status_code: int = 400, campo: str | None = None) -> None:
        self.mensaje = mensaje
        self.status_code = status_code
        self.campo = campo
        super().__init__(mensaje)


@dataclass(slots=True)
class InventarioApplicationService:
    """Orquesta administración de inventario mediante un único puerto."""

    operaciones: OperacionesInventario

    def listar_insumos(self, sede_id: int | None) -> list[dict]:
        return self.operaciones.listar_insumos(sede_id)

    def crear_insumo(self, datos: dict, sede_id: int, actor_id: int) -> dict:
        return self.operaciones.crear_insumo(datos, sede_id, actor_id)

    def actualizar_insumo(self, insumo_id: int, datos: dict, sede_id: int | None, actor_id: int) -> dict:
        return self.operaciones.actualizar_insumo(insumo_id, datos, sede_id, actor_id)

    def registrar_reposicion(self, insumo_id: int, cantidad: Any, motivo: str | None, sede_id: int | None, actor_id: int, costo_unitario: Any = None) -> dict:
        return self.operaciones.registrar_reposicion(insumo_id, cantidad, motivo, sede_id, actor_id, costo_unitario)

    def registrar_ajuste(self, insumo_id: int, stock_objetivo: Any, motivo: str, sede_id: int | None, actor_id: int) -> dict:
        return self.operaciones.registrar_ajuste(insumo_id, stock_objetivo, motivo, sede_id, actor_id)

    def listar_movimientos(self, filtros: dict, sede_id: int | None) -> dict:
        return self.operaciones.listar_movimientos(filtros, sede_id)

    def resumen_movimientos(self, filtros: dict, sede_id: int | None) -> dict:
        return self.operaciones.resumen_movimientos(filtros, sede_id)

    def exportar_kardex(self, filtros: dict, sede_id: int, actor_id: int) -> dict:
        """Valida el periodo (máximo 366 días) y delega la generación del libro y su auditoría."""
        desde, hasta = filtros.get("desde"), filtros.get("hasta")
        if desde is None or hasta is None:
            raise ErrorCasoUsoInventario("Indica el periodo con las fechas «desde» y «hasta».", 400, "desde")
        if desde > hasta:
            raise ErrorCasoUsoInventario("La fecha «desde» no puede ser posterior a «hasta».", 400, "desde")
        if (hasta - desde).days + 1 > MAX_DIAS_RANGO:
            raise ErrorCasoUsoInventario(f"El periodo no puede superar {MAX_DIAS_RANGO} días.", 400, "hasta")
        return self.operaciones.exportar_kardex(filtros, sede_id, actor_id)

    def obtener_receta(self, producto_id: int, sede_id: int | None) -> dict:
        return self.operaciones.obtener_receta(producto_id, sede_id)

    def reemplazar_receta(self, producto_id: int, ingredientes: list[dict], sede_id: int | None, actor_id: int) -> dict:
        return self.operaciones.reemplazar_receta(producto_id, ingredientes, sede_id, actor_id)

    def crear_insumos_lote(self, items: list[dict], sede_id: int, actor_id: int) -> dict:
        return self.operaciones.crear_insumos_lote(items, sede_id, actor_id)

    def reactivar_insumo(self, insumo_id: int, sede_id: int | None, actor_id: int) -> dict:
        return self.operaciones.reactivar_insumo(insumo_id, sede_id, actor_id)

    def listar_productos_desde_carta(self, categoria_ids: list[int], sede_id: int) -> dict:
        return self.operaciones.listar_productos_desde_carta(categoria_ids, sede_id)

    def crear_desde_carta(self, categoria_id: int | None, items: list[dict], sede_id: int, actor_id: int) -> dict:
        return self.operaciones.crear_desde_carta(categoria_id, items, sede_id, actor_id)
