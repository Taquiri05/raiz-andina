"""«Agregar desde la carta»: insumos + recetas de 1 unidad para productos que se venden tal cual."""
from decimal import Decimal

import pytest

from app.models.categoria import Categoria
from app.models.insumo import Insumo
from app.models.movimiento_inventario import MovimientoInventario
from app.models.producto import Producto
from app.models.receta import Receta


@pytest.fixture
def bebidas(app, session, sede_demo):
    """Categoría «Bebidas» de la sede con tres productos."""
    with app.app_context():
        categoria = Categoria(sede_id=sede_demo.id, nombre="Bebidas", orden=1, activo=True)
        session.add(categoria)
        session.flush()
        productos = [
            Producto(sede_id=sede_demo.id, nombre=nombre, precio=5, categoria_id=categoria.id, activo=True)
            for nombre in ("Inca Kola 500 ml", "Agua mineral", "Cerveza Cusqueña")
        ]
        session.add_all(productos)
        session.commit()
        return {"categoria_id": categoria.id, "productos": {p.nombre: p.id for p in productos}}


def _cuerpo(bebidas, *nombres, stock="10", minimo="2"):
    return {
        "categoria_id": bebidas["categoria_id"],
        "items": [{"producto_id": bebidas["productos"][n], "stock_actual": stock, "stock_minimo": minimo} for n in nombres],
    }


def test_crea_insumos_con_el_nombre_exacto_y_recetas_de_una_unidad(app, client, token_recepcionista, bebidas, sede_demo):
    respuesta = client.post("/api/inventario/desde-carta", headers=token_recepcionista, json=_cuerpo(bebidas, "Inca Kola 500 ml", "Agua mineral"))

    assert respuesta.status_code == 201, respuesta.get_json()
    cuerpo = respuesta.get_json()
    assert (cuerpo["insumos_creados"], cuerpo["recetas_creadas"], cuerpo["omitidos"]) == (2, 2, [])
    with app.app_context():
        insumo = Insumo.query.filter_by(sede_id=sede_demo.id, nombre="Inca Kola 500 ml").one()
        assert insumo.unidad == "UNIDAD" and insumo.stock_actual == Decimal("10") and insumo.stock_minimo == Decimal("2")
        receta = Receta.query.filter_by(producto_id=bebidas["productos"]["Inca Kola 500 ml"]).one()
        assert receta.insumo_id == insumo.id and receta.cantidad == Decimal("1")
        assert MovimientoInventario.query.filter_by(insumo_id=insumo.id, tipo="ENTRADA").count() == 1


def test_stock_cero_marca_agotado_y_recalcula_disponibilidad(app, client, token_recepcionista, bebidas):
    client.post("/api/inventario/desde-carta", headers=token_recepcionista, json=_cuerpo(bebidas, "Agua mineral", stock="0"))
    client.post("/api/inventario/desde-carta", headers=token_recepcionista, json=_cuerpo(bebidas, "Cerveza Cusqueña", stock="6"))

    with app.app_context():
        assert Producto.query.get(bebidas["productos"]["Agua mineral"]).agotado_auto is True
        assert Producto.query.get(bebidas["productos"]["Cerveza Cusqueña"]).agotado_auto is False


def test_insumo_con_el_mismo_nombre_se_reutiliza_y_suma_el_stock_inicial(app, client, token_recepcionista, bebidas, sede_demo):
    with app.app_context():
        from app.extensions import db

        db.session.add(Insumo(sede_id=sede_demo.id, nombre="Agua mineral", unidad="UNIDAD", stock_actual=Decimal("4"), stock_minimo=Decimal("1")))
        db.session.commit()

    respuesta = client.post("/api/inventario/desde-carta", headers=token_recepcionista, json=_cuerpo(bebidas, "Agua mineral", stock="6"))

    assert respuesta.status_code == 201
    assert (respuesta.get_json()["insumos_creados"], respuesta.get_json()["insumos_reutilizados"]) == (0, 1)
    with app.app_context():
        insumos = Insumo.query.filter_by(sede_id=sede_demo.id, nombre="Agua mineral").all()
        assert len(insumos) == 1 and insumos[0].stock_actual == Decimal("10")
        assert Receta.query.filter_by(producto_id=bebidas["productos"]["Agua mineral"], insumo_id=insumos[0].id).count() == 1


def test_productos_con_receta_se_omiten_sin_tocarlos(app, client, token_recepcionista, bebidas, sede_demo):
    primero = client.post("/api/inventario/desde-carta", headers=token_recepcionista, json=_cuerpo(bebidas, "Agua mineral"))
    assert primero.status_code == 201

    segundo = client.post("/api/inventario/desde-carta", headers=token_recepcionista, json=_cuerpo(bebidas, "Agua mineral", "Cerveza Cusqueña"))

    assert segundo.status_code == 201
    cuerpo = segundo.get_json()
    assert cuerpo["recetas_creadas"] == 1 and [o["nombre"] for o in cuerpo["omitidos"]] == ["Agua mineral"]
    with app.app_context():
        assert Insumo.query.filter_by(sede_id=sede_demo.id, nombre="Agua mineral").one().stock_actual == Decimal("10")


def test_es_atomico_si_un_item_falla_no_se_crea_nada(app, client, token_recepcionista, bebidas, sede_demo):
    with app.app_context():
        from app.extensions import db

        # Existe pero desactivado: la operación completa debe revertirse.
        db.session.add(Insumo(sede_id=sede_demo.id, nombre="Cerveza Cusqueña", unidad="UNIDAD", stock_actual=0, stock_minimo=0, activo=False))
        db.session.commit()

    respuesta = client.post(
        "/api/inventario/desde-carta", headers=token_recepcionista, json=_cuerpo(bebidas, "Inca Kola 500 ml", "Cerveza Cusqueña")
    )

    assert respuesta.status_code == 409
    with app.app_context():
        assert Insumo.query.filter_by(sede_id=sede_demo.id, nombre="Inca Kola 500 ml").count() == 0
        assert Receta.query.count() == 0
        assert MovimientoInventario.query.count() == 0


def test_valida_stock_y_minimo_no_negativos(client, token_recepcionista, bebidas):
    respuesta = client.post("/api/inventario/desde-carta", headers=token_recepcionista, json=_cuerpo(bebidas, "Agua mineral", stock="-1"))
    assert respuesta.status_code == 400
    respuesta = client.post("/api/inventario/desde-carta", headers=token_recepcionista, json=_cuerpo(bebidas, "Agua mineral", minimo="-1"))
    assert respuesta.status_code == 400


def test_alcance_por_sede_otra_sede_no_puede_usar_la_categoria(app, client, token_admin_sede2, token_recepcionista, bebidas, sede_otra):
    ajena = client.post("/api/inventario/desde-carta", headers=token_admin_sede2, json=_cuerpo(bebidas, "Agua mineral"))
    assert ajena.status_code == 404
    listado = client.get(f"/api/inventario/desde-carta/productos?categoria_id={bebidas['categoria_id']}", headers=token_admin_sede2)
    assert listado.status_code == 404
    with app.app_context():
        assert Insumo.query.filter_by(nombre="Agua mineral").count() == 0


def test_producto_de_otra_categoria_se_rechaza(app, session, client, token_recepcionista, bebidas, sede_demo):
    with app.app_context():
        otra = Categoria(sede_id=sede_demo.id, nombre="Postres", orden=2, activo=True)
        session.add(otra)
        session.flush()
        ajeno = Producto(sede_id=sede_demo.id, nombre="Flan", precio=8, categoria_id=otra.id, activo=True)
        session.add(ajeno)
        session.commit()
        ajeno_id = ajeno.id

    cuerpo = {"categoria_id": bebidas["categoria_id"], "items": [{"producto_id": ajeno_id, "stock_actual": "1", "stock_minimo": "0"}]}
    assert client.post("/api/inventario/desde-carta", headers=token_recepcionista, json=cuerpo).status_code == 400


def test_listado_informa_el_estado_de_cada_producto(app, client, token_recepcionista, bebidas, sede_demo):
    client.post("/api/inventario/desde-carta", headers=token_recepcionista, json=_cuerpo(bebidas, "Agua mineral"))
    with app.app_context():
        from app.extensions import db

        db.session.add(Insumo(sede_id=sede_demo.id, nombre="Cerveza Cusqueña", unidad="UNIDAD", stock_actual=0, stock_minimo=0))
        db.session.commit()

    respuesta = client.get(f"/api/inventario/desde-carta/productos?categoria_id={bebidas['categoria_id']}", headers=token_recepcionista)

    assert respuesta.status_code == 200
    estados = {p["nombre"]: p["estado"] for p in respuesta.get_json()["productos"]}
    assert estados == {"Agua mineral": "CON_RECETA", "Cerveza Cusqueña": "INSUMO_EXISTENTE", "Inca Kola 500 ml": "SIN_CONTROL"}


def test_exige_rol_administrativo(client, bebidas):
    assert client.post("/api/inventario/desde-carta", json=_cuerpo(bebidas, "Agua mineral")).status_code == 401
