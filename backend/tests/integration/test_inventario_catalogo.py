"""Catálogo de insumos comunes y alta en lote (todo o nada, nombres normalizados, alcance por sede)."""
from decimal import Decimal

from app.models.insumo import Insumo
from app.models.movimiento_inventario import MovimientoInventario
from app.modules.inventario.domain import CATALOGO_INSUMOS, CATEGORIAS_INSUMO, UNIDADES_INSUMO, normalizar_nombre


def _item(nombre, unidad="KG", stock="5", minimo="1", categoria="Carnes y aves"):
    return {"nombre": nombre, "unidad": unidad, "categoria": categoria, "stock_actual": stock, "stock_minimo": minimo}


def test_catalogo_es_consistente_con_las_unidades_y_sin_duplicados():
    nombres = []
    for categoria, items in CATALOGO_INSUMOS:
        assert categoria in CATEGORIAS_INSUMO
        for nombre, unidad in items:
            assert unidad in UNIDADES_INSUMO, (nombre, unidad)
            nombres.append(normalizar_nombre(nombre))
    assert len(nombres) == len(set(nombres))
    assert {"Carnes y aves", "Bebidas", "Aceites, condimentos y otros"} <= set(CATEGORIAS_INSUMO)


def test_normalizar_nombre_ignora_tildes_mayusculas_y_espacios():
    assert normalizar_nombre("  Ají   AMARILLO ") == normalizar_nombre("aji amarillo") == "aji amarillo"
    assert normalizar_nombre("Pollo") == normalizar_nombre("pollo")


def test_endpoint_de_catalogo_devuelve_categorias_con_unidad_por_defecto(client, token_recepcionista):
    respuesta = client.get("/api/inventario/catalogo", headers=token_recepcionista)

    assert respuesta.status_code == 200
    categorias = {c["nombre"]: c["items"] for c in respuesta.get_json()["categorias"]}
    assert {"nombre": "Pollo", "unidad": "KG"} in categorias["Carnes y aves"]
    assert {"nombre": "Cuy", "unidad": "UNIDAD"} in categorias["Carnes y aves"]
    assert {"nombre": "Aceite", "unidad": "L"} in categorias["Aceites, condimentos y otros"]
    assert client.get("/api/inventario/catalogo").status_code == 401


def test_crea_varios_insumos_con_categoria_stock_y_movimiento(app, client, token_recepcionista, sede_demo):
    respuesta = client.post(
        "/api/inventario/insumos/lote",
        headers=token_recepcionista,
        json={"items": [_item("Pollo"), _item("Cuy", "UNIDAD", "0", "2"), _item("Aceite", "L", "10", "3", "Aceites, condimentos y otros")]},
    )

    assert respuesta.status_code == 201, respuesta.get_json()
    assert respuesta.get_json()["insumos_creados"] == 3
    with app.app_context():
        pollo = Insumo.query.filter_by(sede_id=sede_demo.id, nombre="Pollo").one()
        assert pollo.categoria == "Carnes y aves" and pollo.stock_actual == Decimal("5") and pollo.activo
        assert MovimientoInventario.query.filter_by(insumo_id=pollo.id, tipo="ENTRADA").count() == 1
        cuy = Insumo.query.filter_by(nombre="Cuy").one()
        assert MovimientoInventario.query.filter_by(insumo_id=cuy.id).count() == 0


def test_es_atomico_un_duplicado_normalizado_revierte_todo(app, session, client, token_recepcionista, sede_demo):
    with app.app_context():
        session.add(Insumo(sede_id=sede_demo.id, nombre="Ají amarillo", unidad="KG", stock_actual=0, stock_minimo=0))
        session.commit()

    respuesta = client.post(
        "/api/inventario/insumos/lote",
        headers=token_recepcionista,
        json={"items": [_item("Papa"), _item("AJI AMARILLO")]},
    )

    assert respuesta.status_code == 409
    assert "Ají amarillo" in respuesta.get_json()["error"]
    with app.app_context():
        assert Insumo.query.filter_by(nombre="Papa").count() == 0
        assert MovimientoInventario.query.count() == 0


def test_rechaza_duplicados_dentro_del_mismo_lote(client, token_recepcionista):
    respuesta = client.post(
        "/api/inventario/insumos/lote", headers=token_recepcionista, json={"items": [_item("Pollo"), _item(" pollo ")]}
    )
    assert respuesta.status_code == 409


def test_valida_stock_minimo_unidad_y_categoria(client, token_recepcionista):
    for cambio in ({"stock_actual": "-1"}, {"stock_minimo": "-2"}, {"unidad": "TONELADA"}, {"categoria": "Inventada"}, {"nombre": "A"}):
        cuerpo = {"items": [{**_item("Pollo"), **cambio}]}
        assert client.post("/api/inventario/insumos/lote", headers=token_recepcionista, json=cuerpo).status_code == 400, cambio
    assert client.post("/api/inventario/insumos/lote", headers=token_recepcionista, json={"items": []}).status_code == 400


def test_alcance_por_sede_la_misma_clave_puede_existir_en_otra_sede(app, session, client, token_recepcionista, token_admin_sede2, sede_otra):
    primero = client.post("/api/inventario/insumos/lote", headers=token_recepcionista, json={"items": [_item("Pollo")]})
    segundo = client.post("/api/inventario/insumos/lote", headers=token_admin_sede2, json={"items": [_item("pollo")]})

    assert primero.status_code == 201 and segundo.status_code == 201
    with app.app_context():
        assert {i.sede_id for i in Insumo.query.filter(Insumo.nombre.in_(["Pollo", "pollo"])).all()} == {
            primero.get_json()["insumos"][0]["sede_id"],
            sede_otra.id,
        }


def test_categoria_se_asigna_al_editar_y_los_existentes_quedan_sin_categoria(client, token_recepcionista):
    creado = client.post(
        "/api/inventario/insumos",
        headers=token_recepcionista,
        json={"nombre": "Sal", "unidad": "KG", "stock_actual": "1", "stock_minimo": "0"},
    ).get_json()
    assert creado["categoria"] is None

    editado = client.put(f"/api/inventario/insumos/{creado['id']}", headers=token_recepcionista, json={"categoria": "Aceites, condimentos y otros"})
    assert editado.status_code == 200 and editado.get_json()["categoria"] == "Aceites, condimentos y otros"
    quitado = client.put(f"/api/inventario/insumos/{creado['id']}", headers=token_recepcionista, json={"categoria": None})
    assert quitado.get_json()["categoria"] is None
