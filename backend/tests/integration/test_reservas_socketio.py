"""Avisos de reserva en tiempo real (RF-NOT-04, Clean 6.76).

Registrado: sala usuario_{id}. Invitado: sala reserva_{id} con el mismo handshake autenticado
que pedidos (código + token, claves propias). Administrador: solo el de la sede de la reserva.
"""
from datetime import timedelta

import pytest

from app.core.domain.tiempo import hoy_lima
from app.extensions import socketio
from app.models.mesa import Mesa

FECHA = str(hoy_lima() + timedelta(days=5))


def _cuerpo(sede_id, hora="19:00"):
    return {
        "sede_id": sede_id, "cliente_nombre": "Rosa Huamán", "cliente_contacto": "987654321",
        "fecha": FECHA, "hora": hora, "num_personas": 4, "tipo_ocasion": "familiar",
    }


@pytest.fixture
def dos_mesas(app, session, mesa_familiar, sede_demo):
    with app.app_context():
        session.add(Mesa(sede_id=sede_demo.id, numero=2, capacidad=6, tipo_ocasion="familiar", activo=True))
        session.commit()


def _jwt(cabecera):
    return cabecera["Authorization"].split(" ", 1)[1]


def _eventos(cliente):
    return [e for e in cliente.get_received() if e["name"] == "reserva_actualizada"]


def _reservar(client, sede_id, hora="19:00", cabecera=None):
    r = client.post("/api/reservas", json=_cuerpo(sede_id, hora), headers=cabecera or {})
    assert r.status_code == 201, r.get_json()
    return r.get_json()


def _socket_invitado(app, creada):
    cliente = socketio.test_client(app, auth={
        "reserva_codigo": creada["codigo_confirmacion"], "reserva_token": creada["token_seguimiento"],
    })
    assert cliente.is_connected()
    ok = cliente.emit("seguir_reserva", {"reserva_id": creada["id"]}, callback=True)
    cliente.get_received()
    return cliente, ok


def test_el_invitado_recibe_la_cancelacion_hecha_por_el_personal(
    app, client, mesa_familiar, sede_demo, token_recepcionista, usuario_recepcionista
):
    creada = _reservar(client, sede_demo.id)
    invitado, ok = _socket_invitado(app, creada)
    assert ok == {"ok": True}
    cancelar = client.patch(
        f"/api/reservas/{creada['id']}/estado", json={"estado": "cancelada"}, headers=token_recepcionista
    )
    assert cancelar.status_code == 200
    recibidos = _eventos(invitado)
    assert len(recibidos) == 1
    datos = recibidos[0]["args"][0]
    assert datos["evento"] == "cancelada" and datos["motivo"] == "personal" and datos["estado"] == "cancelada"
    assert datos["reserva_id"] == creada["id"]
    assert "codigo_confirmacion" not in datos and "cliente_nombre" not in datos and "cliente_contacto" not in datos


def test_el_invitado_recibe_la_cancelacion_que_hace_el_mismo(app, client, mesa_familiar, sede_demo):
    creada = _reservar(client, sede_demo.id)
    invitado, _ = _socket_invitado(app, creada)
    client.post(
        f"/api/reservas/codigo/{creada['codigo_confirmacion']}/cancelar",
        headers={"X-Reserva-Token": creada["token_seguimiento"]},
    )
    datos = _eventos(invitado)[0]["args"][0]
    assert datos["evento"] == "cancelada" and datos["motivo"] == "cliente"


def test_un_invitado_no_puede_seguir_ni_recibir_la_reserva_de_otro(app, client, dos_mesas, sede_demo):
    a = _reservar(client, sede_demo.id)
    b = _reservar(client, sede_demo.id)
    intruso = socketio.test_client(app, auth={
        "reserva_codigo": b["codigo_confirmacion"], "reserva_token": b["token_seguimiento"],
    })
    ok = intruso.emit("seguir_reserva", {"reserva_id": a["id"]}, callback=True)
    intruso.get_received()
    assert ok == {"ok": False}
    client.post(f"/api/reservas/codigo/{a['codigo_confirmacion']}/cancelar",
                headers={"X-Reserva-Token": a["token_seguimiento"]})
    assert _eventos(intruso) == []


@pytest.mark.parametrize("auth", [
    {"reserva_codigo": "POLL-NOEXISTE", "reserva_token": "x"},
    {"reserva_codigo": "POLL-NOEXISTE"},
    {"reserva_token": "x"},
])
def test_el_handshake_de_reserva_invalido_se_rechaza(app, auth):
    assert not socketio.test_client(app, auth=auth).is_connected()


def test_el_token_de_la_reserva_con_otro_codigo_se_rechaza(app, client, dos_mesas, sede_demo):
    a = _reservar(client, sede_demo.id)
    b = _reservar(client, sede_demo.id)
    cliente = socketio.test_client(app, auth={
        "reserva_codigo": a["codigo_confirmacion"], "reserva_token": b["token_seguimiento"],
    })
    assert not cliente.is_connected()


def test_el_contexto_de_reserva_no_sirve_para_pedidos_ni_viceversa(
    app, client, mesa_familiar, sede_demo, pedido_pedidos
):
    creada = _reservar(client, sede_demo.id)
    invitado_reserva, _ = _socket_invitado(app, creada)
    assert invitado_reserva.emit("seguir_pedido", {"pedido_id": pedido_pedidos.id}, callback=True) == {"ok": False}
    invitado_pedido = socketio.test_client(app, auth={
        "pedido_codigo": pedido_pedidos.codigo, "seguimiento_token": pedido_pedidos.token_seguimiento,
    })
    assert invitado_pedido.is_connected()
    assert invitado_pedido.emit("seguir_reserva", {"reserva_id": creada["id"]}, callback=True) == {"ok": False}
    # El token de un pedido tampoco autentica una reserva.
    cruzado = socketio.test_client(app, auth={
        "reserva_codigo": creada["codigo_confirmacion"], "reserva_token": pedido_pedidos.token_seguimiento,
    })
    assert not cruzado.is_connected()


def test_el_cliente_registrado_recibe_los_avisos_de_su_reserva_y_otro_cliente_no(
    app, client, session, mesa_familiar, sede_demo, usuario_cliente, token_cliente, token_cliente2
):
    propio = socketio.test_client(app, auth={"token": _jwt(token_cliente)})
    ajeno = socketio.test_client(app, auth={"token": _jwt(token_cliente2)})
    assert propio.emit("unirse_mi_cuenta", callback=True) == {"ok": True}
    assert ajeno.emit("unirse_mi_cuenta", callback=True) == {"ok": True}
    propio.get_received(), ajeno.get_received()
    session.commit()  # los sockets de prueba comparten la sesión: se cierra la lectura del handshake

    creada = _reservar(client, sede_demo.id, cabecera=token_cliente)
    creados = _eventos(propio)
    assert [e["args"][0]["evento"] for e in creados] == ["creada"]
    assert creados[0]["args"][0]["reserva_id"] == creada["id"]
    assert _eventos(ajeno) == []

    client.post(f"/api/reservas/codigo/{creada['codigo_confirmacion']}/cancelar", headers=token_cliente)
    assert [e["args"][0]["evento"] for e in _eventos(propio)] == ["cancelada"]
    assert _eventos(ajeno) == []


def test_el_administrador_de_la_sede_recibe_los_avisos_y_el_de_otra_sede_no(
    app, client, session, mesa_familiar, sede_demo, sede_otra, token_recepcionista, token_admin_sede2
):
    propio = socketio.test_client(app, auth={"token": _jwt(token_recepcionista)})
    ajeno = socketio.test_client(app, auth={"token": _jwt(token_admin_sede2)})
    assert propio.emit("unirse_alertas_operativas", {"sede_id": sede_demo.id}, callback=True) == {"ok": True}
    assert ajeno.emit("unirse_alertas_operativas", {"sede_id": sede_otra.id}, callback=True) == {"ok": True}
    propio.get_received(), ajeno.get_received()
    session.commit()  # los sockets de prueba comparten la sesión: se cierra la lectura del handshake

    creada = _reservar(client, sede_demo.id)
    assert [e["args"][0]["evento"] for e in _eventos(propio)] == ["creada"]
    assert _eventos(ajeno) == []

