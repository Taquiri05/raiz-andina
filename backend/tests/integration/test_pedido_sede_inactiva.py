"""POST /api/pedidos con la sede desactivada (HU-48 CA2): 409 SEDE_INACTIVA, sin rastro y sin tocar pagos."""
from app.extensions import db
from app.models.detalle_pedido import DetallePedido
from app.models.pedido import Pedido
from app.models.pedido_historial_estado import PedidoHistorialEstado
from app.models.sede import Sede
from app.modules.pedidos.domain.sede import MENSAJE_SEDE_INACTIVA, SEDE_INACTIVA

CUERPO_ESPERADO = {"error": "Esa sede ya no está disponible.", "codigo": "SEDE_INACTIVA"}
INVITADO = {"invitado_nombre": "Rosa Huamán", "invitado_telefono": "987654321", "invitado_email": "rosa@ejemplo.com"}


def _desactivar(app, sede_id):
    with app.app_context():
        db.session.get(Sede, sede_id).activa = False
        db.session.commit()


def _filas(app):
    with app.app_context():
        return (Pedido.query.count(), DetallePedido.query.count(), PedidoHistorialEstado.query.count())


def _pedido(sede_id, producto_id, **extra):
    return {"sede_id": sede_id, "modalidad": "RECOJO", "items": [{"producto_id": producto_id, "cantidad": 1}], **extra}


def test_el_mensaje_y_el_codigo_son_los_de_la_constante_compartida():
    assert CUERPO_ESPERADO == {"error": MENSAJE_SEDE_INACTIVA, "codigo": SEDE_INACTIVA}


def test_sede_activa_sigue_dando_201(client, sede_demo, platillo_visible):
    r = client.post("/api/pedidos", json=_pedido(sede_demo.id, platillo_visible.id, **INVITADO))
    assert r.status_code == 201


def test_invitado_recibe_409_con_el_cuerpo_exacto_y_sin_rastro(client, app, sede_demo, platillo_visible):
    _desactivar(app, sede_demo.id)
    antes = _filas(app)
    r = client.post("/api/pedidos", json=_pedido(sede_demo.id, platillo_visible.id, **INVITADO))
    assert r.status_code == 409 and r.get_json() == CUERPO_ESPERADO
    assert _filas(app) == antes


def test_cliente_autenticado_recibe_409_y_sin_rastro(client, app, sede_demo, platillo_visible, token_cliente):
    _desactivar(app, sede_demo.id)
    antes = _filas(app)
    r = client.post("/api/pedidos", json=_pedido(sede_demo.id, platillo_visible.id), headers=token_cliente)
    assert r.status_code == 409 and r.get_json() == CUERPO_ESPERADO
    assert _filas(app) == antes


def test_sede_inactiva_con_productos_invalidos_responde_409_y_no_422(client, app, sede_demo):
    _desactivar(app, sede_demo.id)
    r = client.post("/api/pedidos", json=_pedido(sede_demo.id, 999999, **INVITADO))
    assert r.status_code == 409 and r.get_json() == CUERPO_ESPERADO


def test_el_esquema_se_valida_antes_que_la_sede(client, app, sede_demo):
    _desactivar(app, sede_demo.id)
    r = client.post("/api/pedidos", json={"sede_id": sede_demo.id, "modalidad": "RECOJO", "items": []})
    assert r.status_code == 400


def test_sede_inexistente_conserva_su_comportamiento(client, platillo_visible):
    r = client.post("/api/pedidos", json=_pedido(987654, platillo_visible.id, **INVITADO))
    assert r.status_code == 422  # productos que no pertenecen a la sede, como antes


def test_repetir_y_crear_pedido_devuelven_el_mismo_codigo_y_mensaje(
    client, app, sede_demo, platillo_visible, pedido_pedidos_cliente, token_cliente
):
    _desactivar(app, sede_demo.id)
    repetir = client.get(f"/api/pedidos/{pedido_pedidos_cliente.id}/repetir", headers=token_cliente)
    crear = client.post("/api/pedidos", json=_pedido(sede_demo.id, platillo_visible.id), headers=token_cliente)
    assert repetir.status_code == crear.status_code == 409
    assert repetir.get_json() == crear.get_json() == {"error": MENSAJE_SEDE_INACTIVA, "codigo": SEDE_INACTIVA}


def test_un_pedido_pendiente_ya_creado_todavia_puede_iniciar_su_pago(client, app, sede_demo, pedido_pedidos, monkeypatch):
    _desactivar(app, sede_demo.id)
    monkeypatch.setattr(
        client.application.extensions["pasarela_pago"],
        "crear_pago",
        lambda **kw: {"id": "mp_sede_inactiva", "exitoso": True, "codigo_error": None},
    )
    r = client.post(
        f"/api/pedidos/{pedido_pedidos.id}/pagos",
        headers={"X-Seguimiento-Token": pedido_pedidos.token_seguimiento},
        json={"metodo": "TARJETA", "monto": 38.50, "token_pago": {"token": "tkn_abc", "payment_method_id": "visa", "installments": 1}},
    )
    assert r.status_code == 201
    assert r.get_json().get("codigo") != SEDE_INACTIVA
