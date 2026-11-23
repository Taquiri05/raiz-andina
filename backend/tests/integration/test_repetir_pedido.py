"""GET /api/pedidos/{id}/repetir (HU-23, RF-PED-09): solo lectura, dueño y reglas de disponibilidad."""
import pytest
from sqlalchemy import event

from app.extensions import db
from app.models.detalle_pedido import DetallePedido
from app.models.pedido import Pedido
from app.models.producto import Producto
from app.models.sede import Sede

NO_ENCONTRADO = {"error": "Pedido no encontrado."}


def _url(pedido_id):
    return f"/api/pedidos/{pedido_id}/repetir"


def _producto(app, **cambios):
    with app.app_context():
        producto = db.session.get(Producto, cambios.pop("id"))
        for campo, valor in cambios.items():
            setattr(producto, campo, valor)
        db.session.commit()


def _cambiar_pedido(app, pedido_id, **cambios):
    with app.app_context():
        pedido = db.session.get(Pedido, pedido_id)
        for campo, valor in cambios.items():
            setattr(pedido, campo, valor)
        db.session.commit()


def test_200_con_sede_y_lineas_originales(client, pedido_pedidos_cliente, platillo_visible, token_cliente, sede_demo):
    r = client.get(_url(pedido_pedidos_cliente.id), headers=token_cliente)
    assert r.status_code == 200
    cuerpo = r.get_json()
    assert cuerpo["sede"] == {"id": sede_demo.id, "nombre": "Sede Central"}
    assert cuerpo["items_no_disponibles"] == []
    assert cuerpo["items_agregables"] == [{
        "producto_id": platillo_visible.id, "nombre": "1/4 Pollo a la Brasa", "cantidad": 1,
        "nota": None, "precio_original": 38.5, "precio_actual": 38.5, "imagen_url": None,
    }]


def test_imagen_url_con_valor_y_con_null(client, app, pedido_pedidos_cliente, platillo_visible, token_cliente, sede_demo, categoria_pollos):
    url = "https://cdn.ejemplo/pollo.jpg"
    _producto(app, id=platillo_visible.id, imagen_url=url)
    with app.app_context():
        sin_foto = Producto(sede_id=sede_demo.id, nombre="Sin foto", precio=10, activo=True, categoria_id=categoria_pollos.id)
        db.session.add(sin_foto)
        db.session.flush()
        db.session.add(DetallePedido(
            pedido_id=pedido_pedidos_cliente.id, producto_id=sin_foto.id,
            nombre_producto="Sin foto", cantidad=1, precio_unitario=10,
        ))
        db.session.commit()
    items = client.get(_url(pedido_pedidos_cliente.id), headers=token_cliente).get_json()["items_agregables"]
    por_nombre = {i["nombre"]: i for i in items}
    assert por_nombre["1/4 Pollo a la Brasa"]["imagen_url"] == url
    assert por_nombre["Sin foto"]["imagen_url"] is None


def test_es_de_solo_lectura(client, app, pedido_pedidos_cliente, token_cliente):
    with app.app_context():
        antes = (Pedido.query.count(), DetallePedido.query.count(), db.session.get(Pedido, pedido_pedidos_cliente.id).estado)
    assert client.get(_url(pedido_pedidos_cliente.id), headers=token_cliente).status_code == 200
    with app.app_context():
        despues = (Pedido.query.count(), DetallePedido.query.count(), db.session.get(Pedido, pedido_pedidos_cliente.id).estado)
    assert antes == despues


def test_precio_cambiado_muestra_original_y_actual(client, app, pedido_pedidos_cliente, platillo_visible, token_cliente):
    _producto(app, id=platillo_visible.id, precio=45.0)
    item = client.get(_url(pedido_pedidos_cliente.id), headers=token_cliente).get_json()["items_agregables"][0]
    assert (item["precio_original"], item["precio_actual"]) == (38.5, 45.0)


@pytest.mark.parametrize(
    "cambios, motivo",
    [({"agotado_manual": True}, "AGOTADO"), ({"agotado_auto": True}, "AGOTADO"), ({"activo": False}, "DESACTIVADO")],
)
def test_producto_no_disponible_se_informa_con_su_motivo(
    client, app, pedido_pedidos_cliente, platillo_visible, token_cliente, cambios, motivo
):
    _producto(app, id=platillo_visible.id, **cambios)
    cuerpo = client.get(_url(pedido_pedidos_cliente.id), headers=token_cliente).get_json()
    assert cuerpo["items_agregables"] == []
    assert cuerpo["items_no_disponibles"] == [
        {"producto_id": platillo_visible.id, "nombre": "1/4 Pollo a la Brasa", "motivo": motivo}
    ]


def test_producto_de_otra_sede_es_otra_sede(client, app, pedido_pedidos_cliente, platillo_visible, token_cliente, sede_otra):
    _producto(app, id=platillo_visible.id, sede_id=sede_otra.id)
    motivo = client.get(_url(pedido_pedidos_cliente.id), headers=token_cliente).get_json()["items_no_disponibles"][0]["motivo"]
    assert motivo == "OTRA_SEDE"


def test_producto_inexistente_es_no_existe_con_el_nombre_del_pedido_original(
    client, app, pedido_pedidos_cliente, token_cliente
):
    # SQLite de pruebas no impone la clave foránea: se simula un producto borrado.
    with app.app_context():
        detalle = DetallePedido.query.filter_by(pedido_id=pedido_pedidos_cliente.id).one()
        detalle.producto_id = 999999
        detalle.nombre_producto = "Plato retirado"
        db.session.commit()
    cuerpo = client.get(_url(pedido_pedidos_cliente.id), headers=token_cliente).get_json()
    assert cuerpo["items_no_disponibles"] == [{"producto_id": 999999, "nombre": "Plato retirado", "motivo": "NO_EXISTE"}]


@pytest.mark.parametrize("estado", ["RECIBIDO", "EN_PREPARACION", "LISTO", "ENTREGADO", "CANCELADO"])
def test_se_puede_repetir_un_pedido_en_cualquier_estado(client, app, pedido_pedidos_cliente, token_cliente, estado):
    _cambiar_pedido(app, pedido_pedidos_cliente.id, estado=estado)
    assert client.get(_url(pedido_pedidos_cliente.id), headers=token_cliente).status_code == 200


def test_sin_token_401(client, pedido_pedidos_cliente):
    assert client.get(_url(pedido_pedidos_cliente.id)).status_code == 401


@pytest.mark.parametrize("token", ["token_recepcionista", "token_cocina", "token_mozo", "token_admin"])
def test_otros_roles_403(client, pedido_pedidos_cliente, request, token):
    cabeceras = request.getfixturevalue(token)
    assert client.get(_url(pedido_pedidos_cliente.id), headers=cabeceras).status_code == 403


def test_404_identico_para_inexistente_ajeno_y_en_mesa(client, app, pedido_pedidos_cliente, token_cliente, token_cliente2, mesa_familiar):
    ajeno = client.get(_url(pedido_pedidos_cliente.id), headers=token_cliente2)
    inexistente = client.get(_url(987654), headers=token_cliente)
    _cambiar_pedido(app, pedido_pedidos_cliente.id, modalidad="EN_MESA", mesa_id=mesa_familiar.id)
    en_mesa = client.get(_url(pedido_pedidos_cliente.id), headers=token_cliente)
    for respuesta in (ajeno, inexistente, en_mesa):
        assert respuesta.status_code == 404
        assert respuesta.get_json() == NO_ENCONTRADO


def test_409_sede_inactiva_sin_productos(client, app, pedido_pedidos_cliente, token_cliente, sede_demo):
    with app.app_context():
        db.session.get(Sede, sede_demo.id).activa = False
        db.session.commit()
    r = client.get(_url(pedido_pedidos_cliente.id), headers=token_cliente)
    assert r.status_code == 409
    assert r.get_json() == {"error": "Esa sede ya no está disponible.", "codigo": "SEDE_INACTIVA"}


def test_una_sola_consulta_a_productos_con_varias_lineas(client, app, pedido_pedidos_cliente, platillo_visible, token_cliente, sede_demo, categoria_pollos):
    with app.app_context():
        for i in range(4):
            producto = Producto(sede_id=sede_demo.id, nombre=f"Plato {i}", precio=10, activo=True, categoria_id=categoria_pollos.id)
            db.session.add(producto)
            db.session.flush()
            db.session.add(DetallePedido(
                pedido_id=pedido_pedidos_cliente.id, producto_id=producto.id,
                nombre_producto=producto.nombre, cantidad=1, precio_unitario=10,
            ))
        db.session.commit()

    consultas = []

    def contar(conn, cursor, statement, *args):
        if "FROM productos" in statement:
            consultas.append(statement)

    motor = db.engine
    event.listen(motor, "before_cursor_execute", contar)
    try:
        r = client.get(_url(pedido_pedidos_cliente.id), headers=token_cliente)
    finally:
        event.remove(motor, "before_cursor_execute", contar)
    assert r.status_code == 200 and len(r.get_json()["items_agregables"]) == 5
    assert len(consultas) == 1
