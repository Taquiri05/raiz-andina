"""Tiempo real del salón: sala del Mozo, aviso de Listo y entrada al KDS."""
import pytest

from app.extensions import socketio
from app.models.mesa import Mesa


@pytest.fixture
def mesa(session, mesa_familiar):
    return session.get(Mesa, mesa_familiar.id)


def _conectar(app, cabecera):
    return socketio.test_client(app, auth={"token": cabecera["Authorization"].split(" ", 1)[1]})


def _unir(cliente, evento, sede_id):
    respuesta = cliente.emit(evento, {"sede_id": sede_id}, callback=True)
    cliente.get_received()
    return respuesta


def _eventos(cliente, nombre):
    return [e["args"][0] for e in cliente.get_received() if e["name"] == nombre]


def test_el_salon_recibe_estado_de_mesa_y_cuenta_solo_de_su_sede(
    app, client, mesa, sede_demo, sede_otra, token_mozo, token_mozo_sede2, token_recepcionista
):
    propio = _conectar(app, token_mozo)
    ajeno = _conectar(app, token_mozo_sede2)
    admin = _conectar(app, token_recepcionista)
    assert _unir(propio, "unirse_salon", sede_demo.id) == {"ok": True}
    assert _unir(ajeno, "unirse_salon", sede_otra.id) == {"ok": True}
    assert _unir(admin, "unirse_salon", sede_demo.id) == {"ok": True}

    client.post("/api/cuentas", headers=token_mozo, json={"mesa_id": mesa.id})

    for cliente in (propio, admin):
        recibidos = cliente.get_received()
        estados = [e["args"][0] for e in recibidos if e["name"] == "mesa_estado"]
        assert estados and estados[0]["estado"] == "OCUPADA" and estados[0]["mesa_id"] == mesa.id
    assert ajeno.get_received() == []


def test_no_se_puede_unir_al_salon_de_otra_sede_ni_con_otro_rol(
    app, sede_demo, sede_otra, token_mozo, token_cocina, token_cliente
):
    assert _unir(_conectar(app, token_mozo), "unirse_salon", sede_otra.id) == {"ok": False}
    assert _unir(_conectar(app, token_cocina), "unirse_salon", sede_demo.id) == {"ok": False}
    assert _unir(_conectar(app, token_cliente), "unirse_salon", sede_demo.id) == {"ok": False}


def test_cocina_marca_listo_y_el_salon_recibe_el_aviso_para_su_mozo(
    app, client, mesa, platillo_visible, sede_demo, token_mozo, token_cocina, token_mozo_sede2, sede_otra
):
    salon = _conectar(app, token_mozo)
    otra_sede = _conectar(app, token_mozo_sede2)
    kds = _conectar(app, token_cocina)
    _unir(salon, "unirse_salon", sede_demo.id)
    _unir(otra_sede, "unirse_salon", sede_otra.id)
    _unir(kds, "unirse_kds", sede_demo.id)

    cuenta = client.post("/api/cuentas", headers=token_mozo, json={"mesa_id": mesa.id}).get_json()
    pedido = client.post(
        f"/api/cuentas/{cuenta['id']}/pedidos", headers=token_mozo,
        json={"items": [{"producto_id": platillo_visible.id, "cantidad": 1}]},
    ).get_json()
    salon.get_received()
    kds.get_received()

    client.post(f"/api/pedidos/{pedido['id']}/enviar-cocina", headers=token_mozo)
    nuevos = _eventos(kds, "nuevo_pedido")
    assert len(nuevos) == 1 and nuevos[0]["mesa_numero"] == mesa.numero and "total" not in nuevos[0]

    client.patch(f"/api/pedidos/{pedido['id']}/estado", headers=token_cocina, json={"estado": "EN_PREPARACION"})
    salon.get_received()
    client.patch(f"/api/pedidos/{pedido['id']}/estado", headers=token_cocina, json={"estado": "LISTO"})
    avisos = _eventos(salon, "pedido_listo")
    assert len(avisos) == 1
    assert avisos[0]["pedido_id"] == pedido["id"] and avisos[0]["mesa_id"] == mesa.id
    assert avisos[0]["mozo_id"] is not None
    assert otra_sede.get_received() == []
