"""Bebidas preparadas en litros, bloqueo de unidad, reactivación por sede y decimales del inventario."""
from decimal import Decimal

import pytest

from app.extensions import db
from app.models.categoria import Categoria
from app.models.insumo import Insumo
from app.models.movimiento_inventario import MovimientoInventario
from app.models.producto import Producto
from app.models.receta import Receta
from app.modules.inventario.domain import cantidad_receta_sugerida, nombre_insumo, unidad_sugerida
from app.services import pago_service

from tests.integration.test_inventario_pagos import _pago_pendiente


@pytest.fixture
def chichas(app, session, sede_demo):
    with app.app_context():
        categoria = Categoria(sede_id=sede_demo.id, nombre="Bebidas", orden=1, activo=True)
        session.add(categoria)
        session.flush()
        productos = [
            Producto(sede_id=sede_demo.id, nombre=nombre, precio=6, categoria_id=categoria.id, activo=True)
            for nombre in ("Chicha morada (vaso)", "Chicha morada (jarra)", "Inca Kola 500 ml", "Limonada")
        ]
        session.add_all(productos)
        session.commit()
        return {"categoria_id": categoria.id, "productos": {p.nombre: p.id for p in productos}}


def _item(chichas, nombre, unidad="L", stock="10", minimo="2", cantidad=None):
    item = {"producto_id": chichas["productos"][nombre], "unidad": unidad, "stock_actual": stock, "stock_minimo": minimo}
    if cantidad is not None:
        item["cantidad_receta"] = cantidad
    return item


# --- reglas puras ---------------------------------------------------------------------------------------------
def test_reglas_de_nombre_unidad_y_cantidad():
    assert nombre_insumo("Chicha morada (vaso)", "L") == "Chicha morada"
    assert nombre_insumo("Chicha morada (jarra)", "L") == "Chicha morada"
    assert nombre_insumo("Limonada - jarra 1 L", "L") == "Limonada"
    assert nombre_insumo("Chicha morada (vaso)", "UNIDAD") == "Chicha morada (vaso)"
    assert [unidad_sugerida(n) for n in ("Chicha morada", "Maracuyá", "Emoliente tibio", "Inca Kola", "Cerveza")] == ["L", "L", "L", "UNIDAD", "UNIDAD"]
    assert cantidad_receta_sugerida("Chicha (vaso)", "L") == Decimal("0.25")
    assert cantidad_receta_sugerida("Chicha (jarra)", "L") == Decimal("1")
    assert cantidad_receta_sugerida("Limonada", "L") == Decimal("0.25")
    assert cantidad_receta_sugerida("Inca Kola", "UNIDAD") == Decimal("1")


# --- Agregar desde la carta en litros -------------------------------------------------------------------------
def test_vaso_y_jarra_comparten_un_unico_insumo_en_litros(app, client, token_recepcionista, chichas, sede_demo):
    cuerpo = {"items": [_item(chichas, "Chicha morada (vaso)", cantidad="0.25"), _item(chichas, "Chicha morada (jarra)", cantidad="1")]}

    respuesta = client.post("/api/inventario/desde-carta", headers=token_recepcionista, json=cuerpo)

    assert respuesta.status_code == 201, respuesta.get_json()
    resultado = respuesta.get_json()
    assert (resultado["insumos_creados"], resultado["recetas_creadas"]) == (1, 2)
    with app.app_context():
        insumo = Insumo.query.filter_by(sede_id=sede_demo.id).one()
        assert (insumo.nombre, insumo.unidad, insumo.categoria) == ("Chicha morada", "L", "Bebidas")
        assert (insumo.stock_actual, insumo.stock_minimo) == (Decimal("10"), Decimal("2"))
        assert MovimientoInventario.query.filter_by(insumo_id=insumo.id).count() == 1
        cantidades = {Producto.query.get(r.producto_id).nombre: r.cantidad for r in Receta.query.filter_by(insumo_id=insumo.id)}
        assert cantidades == {"Chicha morada (vaso)": Decimal("0.25"), "Chicha morada (jarra)": Decimal("1")}


def test_reutiliza_el_insumo_existente_de_la_sede_y_la_unidad_por_defecto_es_unidad(app, client, token_recepcionista, chichas, sede_demo):
    with app.app_context():
        db.session.add(Insumo(sede_id=sede_demo.id, nombre="Chicha morada", unidad="L", stock_actual=Decimal("4"), stock_minimo=Decimal("1")))
        db.session.commit()
    cuerpo = {"items": [_item(chichas, "Chicha morada (vaso)", stock="6"), {"producto_id": chichas["productos"]["Inca Kola 500 ml"], "stock_actual": "5", "stock_minimo": "1"}]}

    respuesta = client.post("/api/inventario/desde-carta", headers=token_recepcionista, json=cuerpo)

    assert respuesta.status_code == 201, respuesta.get_json()
    assert (respuesta.get_json()["insumos_creados"], respuesta.get_json()["insumos_reutilizados"]) == (1, 1)
    with app.app_context():
        assert Insumo.query.filter_by(sede_id=sede_demo.id, nombre="Chicha morada").one().stock_actual == Decimal("10")
        inca = Insumo.query.filter_by(sede_id=sede_demo.id, nombre="Inca Kola 500 ml").one()
        assert (inca.unidad, inca.categoria) == ("UNIDAD", "Bebidas")
        assert Receta.query.filter_by(producto_id=chichas["productos"]["Inca Kola 500 ml"]).one().cantidad == Decimal("1")


def test_insumo_existente_en_otra_unidad_se_rechaza_y_no_deja_nada(app, client, token_recepcionista, chichas, sede_demo):
    with app.app_context():
        db.session.add(Insumo(sede_id=sede_demo.id, nombre="Chicha morada", unidad="KG", stock_actual=0, stock_minimo=0))
        db.session.commit()

    respuesta = client.post("/api/inventario/desde-carta", headers=token_recepcionista, json={"items": [_item(chichas, "Chicha morada (vaso)")]})

    assert respuesta.status_code == 409
    with app.app_context():
        assert Receta.query.count() == 0


def test_el_listado_propone_unidad_nombre_y_cantidad_por_producto(client, token_recepcionista, chichas):
    respuesta = client.get(f"/api/inventario/desde-carta/productos?categoria_id={chichas['categoria_id']}", headers=token_recepcionista)

    assert respuesta.status_code == 200
    por_nombre = {p["nombre"]: p for p in respuesta.get_json()["productos"]}
    vaso, jarra, inca = por_nombre["Chicha morada (vaso)"], por_nombre["Chicha morada (jarra)"], por_nombre["Inca Kola 500 ml"]
    assert (vaso["unidad_sugerida"], jarra["unidad_sugerida"], inca["unidad_sugerida"], por_nombre["Limonada"]["unidad_sugerida"]) == ("L", "L", "UNIDAD", "L")
    assert vaso["opciones"]["L"] == {"nombre_insumo": "Chicha morada", "cantidad_receta": 0.25, "insumo": None}
    assert jarra["opciones"]["L"]["cantidad_receta"] == 1.0
    assert por_nombre["Limonada"]["opciones"]["L"]["cantidad_receta"] == 0.25
    assert inca["opciones"]["UNIDAD"]["cantidad_receta"] == 1.0


# --- Venta y agotado automático ---------------------------------------------------------------------------------
@pytest.mark.parametrize("nombre, receta, esperado", [("Chicha morada (vaso)", "0.25", "9.750"), ("Chicha morada (jarra)", "1", "9.000")])
def test_vender_un_vaso_descuenta_025_l_y_una_jarra_1_l(app, session, client, token_recepcionista, pedido_pedidos, platillo_visible, sede_demo, nombre, receta, esperado):
    with app.app_context():
        producto = session.get(Producto, platillo_visible.id)
        producto.nombre = nombre
        session.commit()
    item = {"producto_id": platillo_visible.id, "unidad": "L", "stock_actual": "10", "stock_minimo": "2", "cantidad_receta": receta}
    assert client.post("/api/inventario/desde-carta", headers=token_recepcionista, json={"items": [item]}).status_code == 201

    with app.app_context():
        pago_id = _pago_pendiente(session, pedido_pedidos.id, f"mp_litros_{receta}")
        resultado = pago_service._aplicar_estado_pago_verificado(f"mp_litros_{receta}", {"encontrado": True, "exitoso": True})

        assert resultado["estado"] == "CONFIRMADO" and pago_id
        insumo = Insumo.query.filter_by(sede_id=sede_demo.id, nombre="Chicha morada").one()
        assert insumo.stock_actual == Decimal(esperado)
        salida = MovimientoInventario.query.filter_by(insumo_id=insumo.id, tipo="SALIDA_VENTA").one()
        assert salida.cantidad == -Decimal(receta)


def test_si_el_stock_en_litros_baja_de_la_receta_el_producto_queda_agotado(app, session, client, token_recepcionista, chichas):
    cuerpo = {"items": [_item(chichas, "Chicha morada (vaso)", stock="0.2", cantidad="0.25"), _item(chichas, "Chicha morada (jarra)", stock="0.2", cantidad="1")]}
    assert client.post("/api/inventario/desde-carta", headers=token_recepcionista, json=cuerpo).status_code == 201

    with app.app_context():
        assert Producto.query.get(chichas["productos"]["Chicha morada (vaso)"]).agotado_auto is True
        assert Producto.query.get(chichas["productos"]["Chicha morada (jarra)"]).agotado_auto is True
        insumo_id = Insumo.query.filter_by(nombre="Chicha morada").one().id

    reposicion = client.post(f"/api/inventario/insumos/{insumo_id}/reposiciones", headers=token_recepcionista, json={"cantidad": "0.3"})
    assert reposicion.status_code == 201
    with app.app_context():
        # 0.5 L alcanza para un vaso (0.25) pero no para una jarra (1 L).
        assert Producto.query.get(chichas["productos"]["Chicha morada (vaso)"]).agotado_auto is False
        assert Producto.query.get(chichas["productos"]["Chicha morada (jarra)"]).agotado_auto is True


# --- Unidad bloqueada con movimientos -----------------------------------------------------------------------------
def test_no_se_cambia_la_unidad_de_un_insumo_con_movimientos(app, client, token_recepcionista, sede_demo):
    creado = client.post("/api/inventario/insumos", headers=token_recepcionista, json={"nombre": "Aceite", "unidad": "L", "stock_actual": "5", "stock_minimo": "1"})
    assert creado.status_code == 201
    insumo_id = creado.get_json()["id"]

    bloqueado = client.put(f"/api/inventario/insumos/{insumo_id}", headers=token_recepcionista, json={"unidad": "ML"})
    permitido = client.put(f"/api/inventario/insumos/{insumo_id}", headers=token_recepcionista, json={"unidad": "L", "nombre": "Aceite vegetal", "stock_minimo": "1.5", "categoria": "Aceites, condimentos y otros"})

    assert bloqueado.status_code == 409
    assert bloqueado.get_json()["error"] == "No se puede cambiar la unidad porque ya tiene movimientos."
    assert permitido.status_code == 200 and permitido.get_json()["nombre"] == "Aceite vegetal" and permitido.get_json()["stock_minimo"] == 1.5
    with app.app_context():
        assert Insumo.query.get(insumo_id).unidad == "L"


def test_sin_movimientos_la_unidad_se_puede_cambiar_y_el_listado_lo_informa(app, client, token_recepcionista):
    creado = client.post("/api/inventario/insumos", headers=token_recepcionista, json={"nombre": "Sal", "unidad": "KG", "stock_actual": "0", "stock_minimo": "0"})
    insumo_id = creado.get_json()["id"]
    lista = {i["id"]: i for i in client.get("/api/inventario/insumos", headers=token_recepcionista).get_json()}
    assert lista[insumo_id]["tiene_movimientos"] is False

    cambiado = client.put(f"/api/inventario/insumos/{insumo_id}", headers=token_recepcionista, json={"unidad": "G"})

    assert cambiado.status_code == 200 and cambiado.get_json()["unidad"] == "G"
    client.post(f"/api/inventario/insumos/{insumo_id}/reposiciones", headers=token_recepcionista, json={"cantidad": "2"})
    lista = {i["id"]: i for i in client.get("/api/inventario/insumos", headers=token_recepcionista).get_json()}
    assert lista[insumo_id]["tiene_movimientos"] is True


# --- Reactivar ---------------------------------------------------------------------------------------------------------
def test_reactivar_vuelve_a_activar_y_recalcula_el_agotado(app, client, token_recepcionista, chichas, sede_demo):
    assert client.post("/api/inventario/desde-carta", headers=token_recepcionista, json={"items": [_item(chichas, "Chicha morada (vaso)", stock="0")]}).status_code == 201
    with app.app_context():
        insumo_id = Insumo.query.filter_by(nombre="Chicha morada").one().id
    client.put(f"/api/inventario/insumos/{insumo_id}", headers=token_recepcionista, json={"activo": False})
    with app.app_context():
        assert Producto.query.get(chichas["productos"]["Chicha morada (vaso)"]).agotado_auto is False

    respuesta = client.post(f"/api/inventario/insumos/{insumo_id}/reactivar", headers=token_recepcionista)

    assert respuesta.status_code == 200 and respuesta.get_json()["activo"] is True
    with app.app_context():
        assert Producto.query.get(chichas["productos"]["Chicha morada (vaso)"]).agotado_auto is True
        from app.models.auditoria import Auditoria

        assert Auditoria.query.filter_by(entidad="insumos", entidad_id=insumo_id, accion="EDITAR").count() >= 2


def test_reactivar_un_insumo_de_otra_sede_devuelve_403(app, client, token_admin_sede2, sede_demo, sede_otra):
    with app.app_context():
        ajeno = Insumo(sede_id=sede_demo.id, nombre="Ajeno", unidad="KG", stock_actual=1, stock_minimo=0, activo=False)
        db.session.add(ajeno)
        db.session.commit()
        ajeno_id = ajeno.id

    respuesta = client.post(f"/api/inventario/insumos/{ajeno_id}/reactivar", headers=token_admin_sede2)

    assert respuesta.status_code == 403
    with app.app_context():
        assert Insumo.query.get(ajeno_id).activo is False


def test_reactivar_exige_ser_administrador_de_sede(client, token_recepcionista):
    assert client.post("/api/inventario/insumos/1/reactivar").status_code == 401


# --- Decimales ------------------------------------------------------------------------------------------------------------
def test_stock_minimo_y_receta_guardan_tres_decimales_sin_redondeo_raro(app, client, token_recepcionista, chichas, sede_demo):
    creado = client.post("/api/inventario/insumos", headers=token_recepcionista, json={"nombre": "Pollo", "unidad": "KG", "stock_actual": "19.65", "stock_minimo": "0.35"})
    assert creado.status_code == 201
    assert (creado.get_json()["stock_actual"], creado.get_json()["stock_minimo"]) == (19.65, 0.35)
    insumo_id = creado.get_json()["id"]
    receta = client.put(
        f"/api/inventario/productos/{chichas['productos']['Inca Kola 500 ml']}/receta", headers=token_recepcionista,
        json={"ingredientes": [{"insumo_id": insumo_id, "cantidad": "0.25"}]},
    )
    assert receta.status_code == 200 and receta.get_json()["ingredientes"][0]["cantidad"] == 0.25
    with app.app_context():
        insumo = Insumo.query.get(insumo_id)
        assert (insumo.stock_actual, insumo.stock_minimo) == (Decimal("19.650"), Decimal("0.350"))
        assert Receta.query.filter_by(insumo_id=insumo_id).one().cantidad == Decimal("0.250")
