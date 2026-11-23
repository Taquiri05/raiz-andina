"""KDS con proyección falsa de Pedidos, sin Flask ni base de datos."""
import pytest

from app.modules.cocina.application.service import ServicioCocina
from app.modules.cocina.domain.tablero import ErrorCocina


class PedidosFalsos:
    def __init__(self): self.llamadas = []
    def listar_pedidos_cocina(self, sede_id):
        self.llamadas.append(("listar", sede_id))
        return [{"id": 3, "codigo": "RA-3", "sede_id": sede_id, "estado": "RECIBIDO", "modalidad": "RECOJO", "tiempo_transcurrido_min": 4, "total": 99, "estado_pago": "CONFIRMADO", "items": [{"nombre_producto": "Pollo", "cantidad": 1, "nota": None, "precio_unitario": 99}]}]
    def cambiar_estado_pedido(self, *args, **kwargs): self.llamadas.append(("avanzar", args, kwargs)); return {"id": args[0], "estado": args[1]}


def test_tablero_usa_la_proyeccion_de_pedidos_y_no_filtra_precios():
    pedidos = PedidosFalsos()
    resultado = ServicioCocina(pedidos).listar_tablero(2, "COCINA")
    assert pedidos.llamadas == [("listar", 2)]
    assert set(resultado[0]) == {"id", "codigo", "sede_id", "estado", "modalidad", "tiempo_transcurrido_min", "minutos_en_estado", "cliente_nombre_corto", "items"}
    assert set(resultado[0]["items"][0]) == {"nombre_producto", "cantidad", "nota"}


def test_el_tablero_no_deja_pasar_datos_personales_del_cliente():
    class ConDatos(PedidosFalsos):
        def listar_pedidos_cocina(self, sede_id):
            fila = super().listar_pedidos_cocina(sede_id)[0]
            fila.update(cliente_nombre_corto="Juan P.", invitado_email="a@b.pe", invitado_telefono="987654321",
                        direccion_entrega="Av. Sol 1", cliente_nombre="Juan Pérez", mp_payment_id="123")
            return [fila]

    fila = ServicioCocina(ConDatos()).listar_tablero(2, "COCINA")[0]
    assert fila["cliente_nombre_corto"] == "Juan P."
    prohibidas = {"invitado_email", "invitado_telefono", "direccion_entrega", "cliente_nombre", "mp_payment_id", "total", "estado_pago"}
    assert prohibidas.isdisjoint(fila)


def test_cocina_no_puede_entregar_y_no_llama_a_pedidos():
    pedidos = PedidosFalsos()
    with pytest.raises(ErrorCocina) as error:
        ServicioCocina(pedidos).avanzar_pedido(3, "ENTREGADO", 2, 9, "COCINA")
    assert error.value.status_code == 403
    assert pedidos.llamadas == []


def test_admin_avanza_usando_la_maquina_de_estados_de_pedidos():
    pedidos = PedidosFalsos()
    resultado = ServicioCocina(pedidos).avanzar_pedido(3, "LISTO", 2, 9, "ADMIN_SEDE")
    assert resultado == {"id": 3, "estado": "LISTO"}
    assert pedidos.llamadas[0][0] == "avanzar"
