"""Adaptador SQLAlchemy de la lectura masiva de productos."""
from typing import Any

from sqlalchemy import select

from app.models.producto import Producto


class SqlAlchemyLecturaProductos:
    """Implementa `LecturaProductos` con una única consulta `WHERE id IN (...)`."""

    def __init__(self, session):
        self._session = session

    def leer_productos(self, ids: list[int]) -> dict[int, dict[str, Any]]:
        filas = self._session.execute(
            select(
                Producto.id,
                Producto.sede_id,
                Producto.nombre,
                Producto.precio,
                Producto.activo,
                Producto.agotado_manual,
                Producto.agotado_auto,
                Producto.imagen_url,
            ).where(Producto.id.in_(ids))
        ).all()
        return {
            fila.id: {
                "sede_id": fila.sede_id,
                "nombre": fila.nombre,
                "precio": fila.precio,
                "activo": bool(fila.activo),
                "agotado_manual": bool(fila.agotado_manual),
                "agotado_auto": bool(fila.agotado_auto),
                "imagen_url": fila.imagen_url,
            }
            for fila in filas
        }
