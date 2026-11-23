"""Casos de uso de Pedidos probados contra un puerto falso."""
from dataclasses import dataclass, field

from app.modules.pedidos.application.service import PedidosApplicationService


@dataclass
class OperacionesPedidosFalsas:
    llamadas: list[tuple] = field(default_factory=list)

    def crear_pedido(self, datos, usuario_id=None):
        self.llamadas.append(("crear", datos, usuario_id))
        return {"id": 31, "codigo": "RA-TEST", **datos, "usuario_id": usuario_id}

    def cambiar_estado_pedido(self, pedido_id, nuevo_estado, sede_id=None, usuario_id=None, rol=None):
        self.llamadas.append(("estado", pedido_id, nuevo_estado, sede_id, usuario_id, rol))
        return {"id": pedido_id, "estado": nuevo_estado}


def test_crear_pedido_delega_en_el_puerto_sin_infraestructura():
    operaciones = OperacionesPedidosFalsas()
    servicio = PedidosApplicationService(operaciones)
    datos = {"sede_id": 4, "items": [{"producto_id": 2, "cantidad": 1}]}

    creado = servicio.crear_pedido(datos, usuario_id=7)

    assert creado["codigo"] == "RA-TEST"
    assert operaciones.llamadas == [("crear", datos, 7)]


def test_cambiar_estado_delega_con_el_contexto_de_autorizacion():
    operaciones = OperacionesPedidosFalsas()
    servicio = PedidosApplicationService(operaciones)

    actualizado = servicio.cambiar_estado_pedido(31, "EN_PREPARACION", sede_id=4, usuario_id=8, rol="COCINA")

    assert actualizado == {"id": 31, "estado": "EN_PREPARACION"}
    assert operaciones.llamadas == [("estado", 31, "EN_PREPARACION", 4, 8, "COCINA")]
