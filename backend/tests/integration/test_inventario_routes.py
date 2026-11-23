"""Integración HTTP de Inventario: RBAC, recetas y movimientos."""
from app.models.producto import Producto


def _crear_insumo(client, token, nombre="Papa", **extra):
    respuesta = client.post(
        "/api/inventario/insumos",
        headers=token,
        json={
            "nombre": nombre,
            "unidad": "KG",
            "stock_actual": "3.000",
            "stock_minimo": "1.000",
            **extra,
        },
    )
    assert respuesta.status_code == 201, respuesta.get_json()
    return respuesta.get_json()


def test_admin_de_sede_registra_reponer_y_consulta_movimientos(client, token_recepcionista, usuario_recepcionista):
    insumo = _crear_insumo(client, token_recepcionista)

    reposicion = client.post(
        f"/api/inventario/insumos/{insumo['id']}/reposiciones",
        headers=token_recepcionista,
        json={"cantidad": "2.500", "motivo": "Compra semanal"},
    )

    assert reposicion.status_code == 201
    assert reposicion.get_json()["insumo"]["stock_actual"] == 5.5
    movimientos = client.get("/api/inventario/movimientos", headers=token_recepcionista)
    assert movimientos.status_code == 200
    assert [m["tipo"] for m in movimientos.get_json()["items"]] == ["ENTRADA", "ENTRADA"]


def test_receta_solo_acepta_insumos_de_la_misma_sede_y_reactiva_producto(
    app, client, token_recepcionista, token_admin_sede2, platillo_visible
):
    insumo = _crear_insumo(client, token_recepcionista, stock_actual="0.000")

    receta = client.put(
        f"/api/inventario/productos/{platillo_visible.id}/receta",
        headers=token_recepcionista,
        json={"ingredientes": [{"insumo_id": insumo["id"], "cantidad": "0.500"}]},
    )
    assert receta.status_code == 200
    with app.app_context():
        assert Producto.query.get(platillo_visible.id).agotado_auto is True

    repuesto = client.post(
        f"/api/inventario/insumos/{insumo['id']}/reposiciones",
        headers=token_recepcionista,
        json={"cantidad": "1.000"},
    )
    assert repuesto.status_code == 201
    with app.app_context():
        assert Producto.query.get(platillo_visible.id).agotado_auto is False

    ajeno = client.put(f"/api/inventario/insumos/{insumo['id']}", headers=token_admin_sede2, json={"stock_minimo": "2.000"})
    assert ajeno.status_code == 404


def test_insumo_desactivado_no_agota_el_producto_ni_se_reactiva_solo(app, client, token_recepcionista, platillo_visible):
    insumo = _crear_insumo(client, token_recepcionista, stock_actual="0.000")
    client.put(
        f"/api/inventario/productos/{platillo_visible.id}/receta",
        headers=token_recepcionista,
        json={"ingredientes": [{"insumo_id": insumo["id"], "cantidad": "0.500"}]},
    )
    with app.app_context():
        assert Producto.query.get(platillo_visible.id).agotado_auto is True

    desactivado = client.put(f"/api/inventario/insumos/{insumo['id']}", headers=token_recepcionista, json={"activo": False})
    assert desactivado.status_code == 200
    with app.app_context():
        assert Producto.query.get(platillo_visible.id).agotado_auto is False

    reactivado = client.put(f"/api/inventario/insumos/{insumo['id']}", headers=token_recepcionista, json={"activo": True})
    assert reactivado.status_code == 200
    with app.app_context():
        assert Producto.query.get(platillo_visible.id).agotado_auto is True


def test_inventario_exige_rol_administrativo(client):
    respuesta = client.get("/api/inventario/insumos")
    assert respuesta.status_code == 401
