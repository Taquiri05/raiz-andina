"""Avisos de lista de espera en tiempo real (RF-NOT-04, HU-38) con Socket.IO REAL (sin mocks).

Unirse exige el token de ESA entrada (invitado) o el JWT de su dueño (registrado), verificado en el servidor.
"""
from datetime import timedelta

from app.core.domain.tiempo import hoy_lima
from app.extensions import db, socketio

FECHA = str(hoy_lima() + timedelta(days=5))
BASE = "/api/reservas/lista-espera"


def _cuerpo(sede_id, hora="19:00", contacto="987654321"):
    return {
        "sede_id": sede_id, "cliente_nombre": "Rosa Huamán", "cliente_contacto": contacto,
        "fecha": FECHA, "hora": hora, "num_personas": 4, "tipo_ocasion": "familiar",
    }


def _jwt(cabecera):
    return cabecera["Authorization"].split(" ", 1)[1]


def _eventos(cliente):
    return [e["args"][0] for e in cliente.get_received() if e["name"] == "lista_espera_actualizada"]


def _escenario(client, sede_id, contacto="911222333", cabecera=None):
    reserva = client.post("/api/reservas", json=_cuerpo(sede_id)).get_json()
    entrada = client.post(BASE, json=_cuerpo(sede_id, contacto=contacto), headers=cabecera or {}).get_json()
    return reserva, entrada


def _cancelar(client, reserva):
    r = client.post(
        f"/api/reservas/codigo/{reserva['codigo_confirmacion']}/cancelar",
        headers={"X-Reserva-Token": reserva["token_seguimiento"]},
    )
    assert r.status_code == 200


def _conectar_invitado(app, entrada):
    cliente = socketio.test_client(
        app, auth={"lista_espera_id": entrada["id"], "lista_espera_token": entrada["token_seguimiento"]}
    )
    assert cliente.is_connected()
    ok = cliente.emit("seguir_lista_espera", {"lista_espera_id": entrada["id"]}, callback=True)
    cliente.get_received()
    return cliente, ok


def test_el_invitado_con_su_token_recibe_el_aviso_sin_datos_personales(app, client, mesa_familiar, sede_demo):
    reserva, entrada = _escenario(client, sede_demo.id)
    invitado, ok = _conectar_invitado(app, entrada)
    assert ok == {"ok": True}
    _cancelar(client, reserva)
    eventos = _eventos(invitado)
    assert len(eventos) == 1
    assert eventos[0] == {
        "id": entrada["id"], "estado": "NOTIFICADO", "sede_id": sede_demo.id, "fecha": FECHA, "hora": "19:00",
    }


def test_un_token_ajeno_o_invalido_no_conecta(app, client, mesa_familiar, sede_demo):
    _, entrada = _escenario(client, sede_demo.id)
    mal = socketio.test_client(app, auth={"lista_espera_id": entrada["id"], "lista_espera_token": "x" * 43})
    assert not mal.is_connected()
    sin = socketio.test_client(app, auth={"lista_espera_id": entrada["id"]})
    assert not sin.is_connected()
    db.session.commit()  # el handshake deja una lectura abierta en la sesión compartida del test
    # El token de una reserva tampoco abre una entrada.
    reserva = client.post("/api/reservas", json=_cuerpo(sede_demo.id, "12:00", "955555555")).get_json()
    por_reserva = socketio.test_client(
        app, auth={"lista_espera_id": entrada["id"], "lista_espera_token": reserva["token_seguimiento"]}
    )
    assert not por_reserva.is_connected()


def test_con_el_token_de_otra_entrada_no_se_une_a_la_ajena_ni_recibe_su_evento(app, client, mesa_familiar, sede_demo):
    reserva, primera = _escenario(client, sede_demo.id, contacto="911000001")
    segunda = client.post(BASE, json=_cuerpo(sede_demo.id, contacto="911000002")).get_json()
    intruso = socketio.test_client(
        app, auth={"lista_espera_id": segunda["id"], "lista_espera_token": segunda["token_seguimiento"]}
    )
    assert intruso.is_connected()
    ok = intruso.emit("seguir_lista_espera", {"lista_espera_id": primera["id"]}, callback=True)
    assert ok == {"ok": False}
    intruso.get_received()
    _cancelar(client, reserva)          # avisa a la primera
    assert _eventos(intruso) == []


def test_el_registrado_dueno_se_une_y_recibe_otro_cliente_no(
    app, client, mesa_familiar, sede_demo, usuario_cliente, token_cliente, token_cliente2
):
    reserva, entrada = _escenario(client, sede_demo.id, cabecera=token_cliente)
    dueno = socketio.test_client(app, auth={"token": _jwt(token_cliente)})
    ajeno = socketio.test_client(app, auth={"token": _jwt(token_cliente2)})
    assert dueno.is_connected() and ajeno.is_connected()
    assert dueno.emit("seguir_lista_espera", {"lista_espera_id": entrada["id"]}, callback=True) == {"ok": True}
    assert ajeno.emit("seguir_lista_espera", {"lista_espera_id": entrada["id"]}, callback=True) == {"ok": False}
    dueno.get_received()
    ajeno.get_received()
    _cancelar(client, reserva)
    assert [e["estado"] for e in _eventos(dueno)] == ["NOTIFICADO"]
    assert _eventos(ajeno) == []


def test_el_personal_no_puede_seguir_una_entrada_ajena(
    app, client, mesa_familiar, sede_demo, token_recepcionista, usuario_recepcionista
):
    _, entrada = _escenario(client, sede_demo.id)
    personal = socketio.test_client(app, auth={"token": _jwt(token_recepcionista)})
    assert personal.is_connected()
    assert personal.emit("seguir_lista_espera", {"lista_espera_id": entrada["id"]}, callback=True) == {"ok": False}


def test_un_invitado_de_entrada_no_puede_seguir_pedidos_ni_reservas(app, client, mesa_familiar, sede_demo):
    reserva, entrada = _escenario(client, sede_demo.id)
    invitado, _ = _conectar_invitado(app, entrada)
    assert invitado.emit("seguir_reserva", {"reserva_id": reserva["id"]}, callback=True) == {"ok": False}
    assert invitado.emit("seguir_pedido", {"pedido_id": 1}, callback=True) == {"ok": False}
