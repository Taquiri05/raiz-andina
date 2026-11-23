"""Reservas de invitado y de cliente registrado (Clean 6.75): token, dueño y seguridad.

El token del invitado sigue el patrón del seguimiento de pedidos (cabecera propia,
solo se guarda el hash, 404 idéntico ante cualquier rechazo). Contrato D1-A para
POST /api/reservas/cancelar: reservas antiguas, solo el código; nuevas, token o JWT del dueño.
"""
from datetime import timedelta

import pytest

from app.core.domain.tiempo import hoy_lima
from app.models.mesa import Mesa
from app.models.reserva import Reserva
from app.models.usuario import Usuario

FECHA = str(hoy_lima() + timedelta(days=5))
NO_ENCONTRADA = "Código de confirmación no encontrado."


def _cuerpo(sede_id, hora="19:00", **extra):
    base = {
        "sede_id": sede_id, "cliente_nombre": "Rosa Huamán", "cliente_contacto": "987654321",
        "fecha": FECHA, "hora": hora, "num_personas": 4, "tipo_ocasion": "familiar",
    }
    base.update(extra)
    return base


@pytest.fixture
def dos_mesas(app, session, mesa_familiar, sede_demo):
    """Segunda mesa familiar: permite reservar a la misma hora dos veces."""
    with app.app_context():
        session.add(Mesa(sede_id=sede_demo.id, numero=2, capacidad=6, tipo_ocasion="familiar", activo=True))
        session.commit()


def _fila(app, codigo):
    with app.app_context():
        r = Reserva.query.filter_by(codigo_confirmacion=codigo).one()
        return {"usuario_id": r.usuario_id, "hash": r.seguimiento_token_hash, "estado": r.estado}


def _invitado(client, sede_id, **extra):
    r = client.post("/api/reservas", json=_cuerpo(sede_id, **extra))
    assert r.status_code == 201, r.get_json()
    return r.get_json()


def _con_token(token):
    return {"X-Reserva-Token": token}


# --- creación ---------------------------------------------------------------------------


def test_el_invitado_recibe_el_token_una_vez_y_solo_queda_su_hash(client, app, mesa_familiar, sede_demo):
    creada = _invitado(client, sede_demo.id)
    token = creada["token_seguimiento"]
    fila = _fila(app, creada["codigo_confirmacion"])
    assert fila["usuario_id"] is None and fila["hash"] and fila["hash"] != token and len(fila["hash"]) == 64
    vista = client.get(f"/api/reservas/codigo/{creada['codigo_confirmacion']}", headers=_con_token(token)).get_json()
    assert "token_seguimiento" not in vista and "seguimiento_token_hash" not in vista and "usuario_id" not in vista


def test_el_invitado_sigue_obligado_a_dar_nombre_y_contacto(client, mesa_familiar, sede_demo):
    cuerpo = _cuerpo(sede_demo.id)
    del cuerpo["cliente_nombre"]
    respuesta = client.post("/api/reservas", json=cuerpo)
    assert respuesta.status_code == 400 and "cliente_nombre" in respuesta.get_json()["detalles"]


def test_el_registrado_queda_como_dueno_sin_token(client, app, mesa_familiar, sede_demo, usuario_cliente, token_cliente):
    r = client.post("/api/reservas", json=_cuerpo(sede_demo.id), headers=token_cliente)
    assert r.status_code == 201
    cuerpo = r.get_json()
    assert "token_seguimiento" not in cuerpo
    fila = _fila(app, cuerpo["codigo_confirmacion"])
    assert fila["usuario_id"] == usuario_cliente.id and fila["hash"] is None


def test_el_usuario_nunca_se_toma_del_cuerpo(client, app, mesa_familiar, sede_demo, usuario_cliente, token_cliente):
    r = client.post("/api/reservas", json=_cuerpo(sede_demo.id, usuario_id=9999), headers=token_cliente)
    assert r.status_code == 400  # campo desconocido: el esquema lo rechaza, no lo acepta
    with app.app_context():
        assert Reserva.query.count() == 0


def test_el_registrado_puede_omitir_nombre_y_contacto_si_su_perfil_los_tiene(
    client, app, session, mesa_familiar, sede_demo, usuario_cliente, token_cliente
):
    with app.app_context():
        cliente = session.get(Usuario, usuario_cliente.id)
        cliente.telefono = "912345678"
        session.commit()
    cuerpo = _cuerpo(sede_demo.id)
    del cuerpo["cliente_nombre"], cuerpo["cliente_contacto"]
    r = client.post("/api/reservas", json=cuerpo, headers=token_cliente)
    assert r.status_code == 201
    with app.app_context():
        reserva = Reserva.query.filter_by(codigo_confirmacion=r.get_json()["codigo_confirmacion"]).one()
        assert reserva.cliente_nombre == "Cliente Prueba" and reserva.cliente_contacto == "912345678"


def test_el_registrado_sin_telefono_en_el_perfil_recibe_400(client, mesa_familiar, sede_demo, usuario_cliente, token_cliente):
    cuerpo = _cuerpo(sede_demo.id)
    del cuerpo["cliente_nombre"], cuerpo["cliente_contacto"]
    r = client.post("/api/reservas", json=cuerpo, headers=token_cliente)
    assert r.status_code == 400 and r.get_json()["campo"] == "cliente_contacto"


def test_el_personal_que_reserva_no_queda_como_dueno(client, app, mesa_familiar, sede_demo, usuario_admin, token_admin):
    r = client.post("/api/reservas", json=_cuerpo(sede_demo.id), headers=token_admin)
    assert r.status_code == 201 and r.get_json()["token_seguimiento"]
    assert _fila(app, r.get_json()["codigo_confirmacion"])["usuario_id"] is None


def test_invitado_y_registrado_compiten_por_la_misma_mesa_sin_cambiar_el_comportamiento(
    client, mesa_familiar, sede_demo, usuario_cliente, token_cliente
):
    assert client.post("/api/reservas", json=_cuerpo(sede_demo.id)).status_code == 201
    segunda = client.post("/api/reservas", json=_cuerpo(sede_demo.id), headers=token_cliente)
    assert segunda.status_code == 409
    assert segunda.get_json()["detalles"] == [{"lista_espera_disponible": True}]


# --- consulta y cancelación del invitado -----------------------------------------------


def test_consulta_del_invitado_exige_su_token(client, mesa_familiar, sede_demo):
    creada = _invitado(client, sede_demo.id)
    url = f"/api/reservas/codigo/{creada['codigo_confirmacion']}"
    assert client.get(url, headers=_con_token(creada["token_seguimiento"])).status_code == 200
    sin_token = client.get(url)
    mal_token = client.get(url, headers=_con_token("x" * 43))
    inexistente = client.get("/api/reservas/codigo/POLL-NOEXISTE", headers=_con_token(creada["token_seguimiento"]))
    for respuesta in (sin_token, mal_token, inexistente):
        assert respuesta.status_code == 404
        assert respuesta.get_json() == {"error": NO_ENCONTRADA}


def test_el_invitado_cancela_con_su_token(client, app, mesa_familiar, sede_demo):
    creada = _invitado(client, sede_demo.id)
    r = client.post(
        f"/api/reservas/codigo/{creada['codigo_confirmacion']}/cancelar",
        headers=_con_token(creada["token_seguimiento"]),
    )
    assert r.status_code == 200
    assert _fila(app, creada["codigo_confirmacion"])["estado"] == "cancelada"


def test_un_invitado_no_ve_ni_cancela_la_reserva_de_otro(client, app, dos_mesas, sede_demo):
    a = _invitado(client, sede_demo.id)
    b = _invitado(client, sede_demo.id)
    intruso = _con_token(b["token_seguimiento"])
    assert client.get(f"/api/reservas/codigo/{a['codigo_confirmacion']}", headers=intruso).status_code == 404
    cancelar = client.post(f"/api/reservas/codigo/{a['codigo_confirmacion']}/cancelar", headers=intruso)
    assert cancelar.status_code == 404 and cancelar.get_json() == {"error": NO_ENCONTRADA}
    assert _fila(app, a["codigo_confirmacion"])["estado"] == "pendiente"


def test_cancelar_por_codigo_responde_igual_si_no_existe_es_ajena_o_el_token_es_incorrecto(client, app, dos_mesas, sede_demo):
    a = _invitado(client, sede_demo.id)
    b = _invitado(client, sede_demo.id)
    url = f"/api/reservas/codigo/{a['codigo_confirmacion']}/cancelar"
    respuestas = {
        "inexistente": client.post("/api/reservas/codigo/POLL-NOEXISTE/cancelar", headers=_con_token(a["token_seguimiento"])),
        "ajena": client.post(url, headers=_con_token(b["token_seguimiento"])),
        "token_incorrecto": client.post(url, headers=_con_token("x" * 43)),
        "sin_token": client.post(url),
    }
    for nombre, respuesta in respuestas.items():
        assert respuesta.status_code == 404, nombre
        assert respuesta.get_json() == {"error": NO_ENCONTRADA}, nombre
    assert len({(r.status_code, r.get_data()) for r in respuestas.values()}) == 1
    assert _fila(app, a["codigo_confirmacion"])["estado"] == "pendiente"


def test_el_token_de_seguimiento_de_pedidos_no_abre_una_reserva(client, mesa_familiar, sede_demo):
    creada = _invitado(client, sede_demo.id)
    r = client.get(
        f"/api/reservas/codigo/{creada['codigo_confirmacion']}",
        headers={"X-Seguimiento-Token": creada["token_seguimiento"]},
    )
    assert r.status_code == 404  # la cabecera de pedidos no es la de reservas


# --- cliente registrado ----------------------------------------------------------------


def test_el_dueno_registrado_consulta_y_cancela_con_su_jwt(client, app, mesa_familiar, sede_demo, usuario_cliente, token_cliente):
    codigo = client.post("/api/reservas", json=_cuerpo(sede_demo.id), headers=token_cliente).get_json()["codigo_confirmacion"]
    assert client.get(f"/api/reservas/codigo/{codigo}", headers=token_cliente).status_code == 200
    assert client.post(f"/api/reservas/codigo/{codigo}/cancelar", headers=token_cliente).status_code == 200
    assert _fila(app, codigo)["estado"] == "cancelada"


def test_otro_cliente_registrado_no_accede_a_la_reserva(client, app, mesa_familiar, sede_demo, usuario_cliente, token_cliente, token_cliente2):
    codigo = client.post("/api/reservas", json=_cuerpo(sede_demo.id), headers=token_cliente).get_json()["codigo_confirmacion"]
    assert client.get(f"/api/reservas/codigo/{codigo}", headers=token_cliente2).status_code == 404
    assert client.post(f"/api/reservas/codigo/{codigo}/cancelar", headers=token_cliente2).status_code == 404
    assert client.post(f"/api/reservas/codigo/{codigo}/cancelar").status_code == 404
    assert _fila(app, codigo)["estado"] == "pendiente"


def test_mis_reservas_solo_devuelve_las_propias(client, dos_mesas, sede_demo, usuario_cliente, token_cliente, token_cliente2):
    client.post("/api/reservas", json=_cuerpo(sede_demo.id), headers=token_cliente)
    client.post("/api/reservas", json=_cuerpo(sede_demo.id, hora="21:00"), headers=token_cliente)
    _invitado(client, sede_demo.id, hora="20:00")
    propias = client.get("/api/reservas/mis-reservas", headers=token_cliente).get_json()
    assert propias["total"] == 2 and len(propias["reservas"]) == 2
    assert all("usuario_id" not in r and "seguimiento_token_hash" not in r for r in propias["reservas"])
    assert propias["reservas"][0]["hora"] >= propias["reservas"][1]["hora"]
    assert client.get("/api/reservas/mis-reservas", headers=token_cliente2).get_json()["total"] == 0
    pagina = client.get("/api/reservas/mis-reservas?por_pagina=1&pagina=2", headers=token_cliente).get_json()
    assert pagina["total"] == 2 and len(pagina["reservas"]) == 1


def test_mis_reservas_exige_sesion_de_cliente(client, usuario_admin, token_admin):
    assert client.get("/api/reservas/mis-reservas").status_code == 401
    assert client.get("/api/reservas/mis-reservas", headers=token_admin).status_code == 403


# --- contrato D1-A de POST /api/reservas/cancelar ---------------------------------------


def test_d1a_la_reserva_antigua_se_cancela_solo_con_el_codigo(client, reserva_pendiente):
    r = client.post("/api/reservas/cancelar", json={"codigo_confirmacion": reserva_pendiente.codigo_confirmacion})
    assert r.status_code == 200


def test_d1a_la_reserva_nueva_de_invitado_no_se_cancela_solo_con_el_codigo(client, app, mesa_familiar, sede_demo):
    creada = _invitado(client, sede_demo.id)
    codigo = creada["codigo_confirmacion"]
    solo_codigo = client.post("/api/reservas/cancelar", json={"codigo_confirmacion": codigo})
    inexistente = client.post("/api/reservas/cancelar", json={"codigo_confirmacion": "POLL-NOEXISTE"})
    assert solo_codigo.status_code == inexistente.status_code == 404
    assert solo_codigo.get_json() == inexistente.get_json() == {"error": NO_ENCONTRADA}
    assert _fila(app, codigo)["estado"] == "pendiente"
    con_token = client.post(
        "/api/reservas/cancelar", json={"codigo_confirmacion": codigo}, headers=_con_token(creada["token_seguimiento"])
    )
    assert con_token.status_code == 200 and _fila(app, codigo)["estado"] == "cancelada"


def test_d1a_la_reserva_nueva_de_registrado_exige_el_jwt_del_dueno(
    client, app, mesa_familiar, sede_demo, usuario_cliente, token_cliente, token_cliente2
):
    codigo = client.post("/api/reservas", json=_cuerpo(sede_demo.id), headers=token_cliente).get_json()["codigo_confirmacion"]
    cuerpo = {"codigo_confirmacion": codigo}
    assert client.post("/api/reservas/cancelar", json=cuerpo).status_code == 404
    assert client.post("/api/reservas/cancelar", json=cuerpo, headers=token_cliente2).status_code == 404
    assert client.post("/api/reservas/cancelar", json=cuerpo, headers=token_cliente).status_code == 200
    assert _fila(app, codigo)["estado"] == "cancelada"


# --- límite de peticiones ----------------------------------------------------------------


def test_el_acceso_por_codigo_tiene_limite_de_peticiones(client):
    codigos = [client.post("/api/reservas/cancelar", json={"codigo_confirmacion": f"POLL-X{i:04d}"}).status_code for i in range(12)]
    assert codigos[:10] == [404] * 10
    assert 429 in codigos[10:]
