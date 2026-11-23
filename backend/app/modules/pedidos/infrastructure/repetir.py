"""Adaptadores de infraestructura para repetir un pedido (HU-23): lectura del pedido y puerto a Menú."""
from typing import Any

from sqlalchemy import select

from app.extensions import db
from app.models.pedido import Pedido
from app.models.sede import Sede
from app.modules.menu.bootstrap import crear_consulta_productos


class LecturaPedidoSql:
    """Implementa `LecturaPedidoParaRepetir`: solo el pedido del cliente y que no sea EN_MESA."""

    def obtener_para_repetir(self, pedido_id: int, usuario_id: int) -> dict[str, Any] | None:
        pedido = db.session.execute(
            select(Pedido).where(
                Pedido.id == pedido_id,
                Pedido.usuario_id == usuario_id,
                Pedido.modalidad != "EN_MESA",
            )
        ).unique().scalar_one_or_none()
        if pedido is None:
            return None
        sede = db.session.get(Sede, pedido.sede_id)
        return {
            "sede": {"id": sede.id, "nombre": sede.nombre, "activa": bool(sede.activa)},
            "detalles": [
                {
                    "producto_id": d.producto_id,
                    "nombre_producto": d.nombre_producto,
                    "cantidad": d.cantidad,
                    "nota": d.nota,
                    "precio_unitario": d.precio_unitario,
                }
                for d in pedido.detalles
            ],
        }


class ProductosDeMenu:
    """Implementa `ConsultaProductosMenu` delegando en el módulo Menú."""

    def consultar_productos(self, ids: list[int]) -> dict[int, dict[str, Any]]:
        return crear_consulta_productos().ejecutar(ids)
