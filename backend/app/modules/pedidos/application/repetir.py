"""Caso de uso: repetir un pedido anterior (HU-23, RF-PED-09). Solo lectura."""
from dataclasses import dataclass
from typing import Any

from app.modules.pedidos.domain.repetir import armar_lineas, pedido_no_encontrado
from app.modules.pedidos.domain.sede import exigir_sede_activa

from .ports import ConsultaProductosMenu, LecturaPedidoParaRepetir


@dataclass(slots=True)
class RepetirPedido:
    """Arma las líneas del carrito a partir de un pedido anterior del cliente.

    No crea pedidos ni cambia estados. Se puede repetir un pedido en cualquier
    estado, incluido CANCELADO.
    """

    pedidos: LecturaPedidoParaRepetir
    menu: ConsultaProductosMenu

    def ejecutar(self, pedido_id: int, usuario_id: int) -> dict[str, Any]:
        pedido = self.pedidos.obtener_para_repetir(pedido_id, usuario_id)
        if pedido is None:
            raise pedido_no_encontrado()
        sede = pedido["sede"]
        exigir_sede_activa(sede["activa"])

        ids = list(dict.fromkeys(d["producto_id"] for d in pedido["detalles"]))
        productos = self.menu.consultar_productos(ids) if ids else {}
        agregables, no_disponibles = armar_lineas(pedido["detalles"], productos, sede["id"])
        return {
            "sede": {"id": sede["id"], "nombre": sede["nombre"]},
            "items_agregables": [
                {
                    "producto_id": linea.producto_id,
                    "nombre": linea.nombre,
                    "cantidad": linea.cantidad,
                    "nota": linea.nota,
                    "precio_original": linea.precio_original,
                    "precio_actual": linea.precio_actual,
                    "imagen_url": linea.imagen_url,
                }
                for linea in agregables
            ],
            "items_no_disponibles": [
                {"producto_id": linea.producto_id, "nombre": linea.nombre, "motivo": linea.motivo}
                for linea in no_disponibles
            ],
        }
