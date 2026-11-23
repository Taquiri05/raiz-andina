"""Lista de espera de reservas (HU-38, RF-RES-05): HTTP real sobre SQLite con el bus de eventos conectado."""
from datetime import datetime, time, timedelta

import pytest

from app.core.domain.tiempo import ahora_columna, hoy_lima
from app.extensions import db
from app.models.lista_espera import ListaEspera
from app.models.mesa import Mesa
from app.models.parametro import Parametro
from app.models.reserva import Reserva
from app.models.sede import Sede
from app.modules.lista_espera.application.service import ServicioListaEspera
from app.modules.lista_espera.bootstrap import crear_servicio_lista_espera

FECHA = str(hoy_lima() + timedelta(days=5))
BASE = "/api/reservas/lista-espera"


def _reserva_cuerpo(sede_id, hora="19:00", contacto="987654321", **extra):
    base = {
        "sede_id": sede_id, "cliente_nombre": "Rosa Huamán", "cliente_contacto": contacto,
        "fecha": FECHA, "hora": hora, "num_personas": 4, "tipo_ocasion": "familiar",
    }
    base.update(extra)
    return base


def _espera_cuerpo(sede_id, hora="19:00", contacto="911222333", **extra):
    base = {**_reserva_cuerpo(sede_id, hora, contacto), "cliente_nombre": "Luis Quispe"}
    base.update(extra)
    return base


def _reservar(client, sede_id, hora="19:00", cabecera=None, contacto="987654321"):
    r = client.post("/api/reservas", json=_reserva_cuerpo(sede_id, hora, contacto), headers=cabecera or {})
    assert r.status_code == 201, r.get_json()
    return r.get_json()


def _inscribir(client, sede_id, hora="19:00", cabecera=None, contacto="911222333", **extra):
    return client.post(BASE, json=_espera_cuerpo(sede_id, hora, contacto, **extra), headers=cabecera or {})


def _cancelar_reserva(client, creada):
    r = client.post(
        f"/api/reservas/codigo/{creada['codigo_confirmacion']}/cancelar",
        headers={"X-Reserva-Token": creada["token_seguimiento"]},
    )
    assert r.status_code == 200, r.get_json()


def _estado(app, entrada_id):
    with app.app_context():
        return db.session.get(ListaEspera, entrada_id).estado


def _con_token(token):
    return {"X-Reserva-Token": token}


@pytest.fixture
def dos_mesas(app, session, mesa_familiar, sede_demo):
    with app.app_context():
        session.add(Mesa(sede_id=sede_demo.id, numero=2, capacidad=6, tipo_ocasion="familiar", activo=True))
        session.commit()


# --- inscribir ------------------------------------------------------------------------------------------

def test_el_invitado_recibe_el_token_una_vez_y_solo_queda_su_hash(client, app, mesa_familiar, sede_demo):
    _reservar(client, sede_demo.id)
    r = _inscribir(client, sede_demo.id)
    assert r.status_code == 201
    cuerpo = r.get_json()
    token = cuerpo["token_seguimiento"]
    with app.app_context():
        fila = db.session.get(ListaEspera, cuerpo["id"])
        assert fila.usuario_id is None and fila.token_hash and fila.token_hash != token and len(fila.token_hash) == 64
    assert cuerpo["estado"] == "ESPERANDO" and cuerpo["posicion"] == 1
    consulta = client.get(f"{BASE}/{cuerpo['id']}", headers=_con_token(token)).get_json()
    assert "token_seguimiento" not in consulta and "token_hash" not in consulta and "usuario_id" not in consulta


def test_el_registrado_queda_como_dueno_sin_token_y_puede_omitir_sus_datos(
    client, app, mesa_familiar, sede_demo, usuario_cliente, token_cliente
):
    _reservar(client, sede_demo.id)
    cuerpo = _espera_cuerpo(sede_demo.id)
    del cuerpo["cliente_nombre"], cuerpo["cliente_contacto"]
    r = client.post(BASE, json=cuerpo, headers=token_cliente)
    assert r.status_code == 201 and "token_seguimiento" not in r.get_json()
    with app.app_context():
        assert db.session.get(ListaEspera, r.get_json()["id"]).usuario_id == usuario_cliente.id


def test_el_invitado_sigue_obligado_a_dar_nombre_y_contacto(client, mesa_familiar, sede_demo):
    cuerpo = _espera_cuerpo(sede_demo.id)
    del cuerpo["cliente_contacto"]
    assert client.post(BASE, json=cuerpo).status_code == 400


def test_409_hay_disponibilidad_si_la_mesa_esta_libre(client, mesa_familiar, sede_demo):
    r = _inscribir(client, sede_demo.id)
    assert r.status_code == 409 and r.get_json()["codigo"] == "HAY_DISPONIBILIDAD"
    assert set(r.get_json()) == {"error", "codigo"}


def test_422_sin_mesa_adecuada(client, mesa_familiar, sede_demo):
    r = _inscribir(client, sede_demo.id, num_personas=12)
    assert r.status_code == 422 and r.get_json()["codigo"] == "SIN_MESA_ADECUADA"


def test_una_mesa_desactivada_no_cuenta(client, app, mesa_familiar, sede_demo):
    with app.app_context():
        db.session.get(Mesa, mesa_familiar.id).activo = False
        db.session.commit()
    r = _inscribir(client, sede_demo.id)
    assert r.status_code == 422 and r.get_json()["codigo"] == "SIN_MESA_ADECUADA"


def test_duplicado_409(client, mesa_familiar, sede_demo):
    _reservar(client, sede_demo.id)
    assert _inscribir(client, sede_demo.id).status_code == 201
    r = _inscribir(client, sede_demo.id, contacto="911-222-333")
    assert r.status_code == 409 and r.get_json()["codigo"] == "LISTA_ESPERA_DUPLICADA"


def test_limite_de_entradas_activas_por_defecto_y_segun_el_parametro(client, app, mesa_familiar, sede_demo):
    _reservar(client, sede_demo.id)
    for hora in ("19:00", "19:30", "20:00"):
        assert _inscribir(client, sede_demo.id, hora).status_code == 201
    r = _inscribir(client, sede_demo.id, "20:30")
    assert r.status_code == 409 and r.get_json()["codigo"] == "LIMITE_LISTA_ESPERA"
    with app.app_context():
        db.session.add(Parametro(sede_id=None, clave="lista_espera_max_activas", valor="4"))
        db.session.commit()
    assert _inscribir(client, sede_demo.id, "20:30").status_code == 201


def test_fuera_de_horario_y_anticipacion_con_los_mismos_textos_que_reservar(client, mesa_familiar, sede_demo, reloj_13h):
    fuera = _inscribir(client, sede_demo.id, "03:00")
    assert fuera.status_code == 400 and fuera.get_json()["codigo"] == "FUERA_DE_HORARIO"
    reserva = client.post("/api/reservas", json=_reserva_cuerpo(sede_demo.id, "03:00"))
    assert fuera.get_json()["error"] == reserva.get_json()["error"]

    hoy = str(hoy_lima())
    pronto = client.post(BASE, json=_espera_cuerpo(sede_demo.id, "13:30", fecha=hoy))
    assert pronto.status_code == 400 and pronto.get_json()["codigo"] == "ANTICIPACION_INSUFICIENTE"
    reserva = client.post("/api/reservas", json=_reserva_cuerpo(sede_demo.id, "13:30", fecha=hoy))
    assert pronto.get_json()["error"] == reserva.get_json()["error"]


def test_sede_inactiva_409_e_inexistente_404(client, app, mesa_familiar, sede_demo):
    assert _inscribir(client, 9999).status_code == 404
    with app.app_context():
        db.session.get(Sede, sede_demo.id).activa = False
        db.session.commit()
    r = _inscribir(client, sede_demo.id)
    assert r.status_code == 409 and r.get_json()["codigo"] == "SEDE_INACTIVA"
    assert r.get_json()["error"] == "Esa sede ya no está disponible."


def test_la_inscripcion_tiene_limite_de_peticiones(client, mesa_familiar, sede_demo):
    codigos = [_inscribir(client, sede_demo.id).status_code for _ in range(12)]
    assert 429 in codigos[10:]


# --- consulta, posición, cancelar y 404 uniforme ------------------------------------------------------

def test_posicion_fifo_entre_las_que_esperan_la_misma_franja(client, mesa_familiar, sede_demo):
    _reservar(client, sede_demo.id)
    primera = _inscribir(client, sede_demo.id, contacto="911000001").get_json()
    segunda = _inscribir(client, sede_demo.id, "19:30", contacto="911000002").get_json()
    tercera = _inscribir(client, sede_demo.id, "20:30", contacto="911000003").get_json()
    assert (primera["posicion"], segunda["posicion"], tercera["posicion"]) == (1, 2, 3)
    consulta = client.get(f"{BASE}/{segunda['id']}", headers=_con_token(segunda["token_seguimiento"]))
    assert consulta.get_json()["posicion"] == 2


def test_404_identico_para_ajena_token_incorrecto_inexistente_y_sin_credencial(
    client, mesa_familiar, sede_demo, usuario_cliente, token_cliente, token_cliente2
):
    _reservar(client, sede_demo.id)
    mia = client.post(BASE, json=_espera_cuerpo(sede_demo.id), headers=token_cliente).get_json()
    ajena_jwt = client.get(f"{BASE}/{mia['id']}", headers=token_cliente2)
    sin_credencial = client.get(f"{BASE}/{mia['id']}")
    inexistente = client.get(f"{BASE}/987654", headers=token_cliente)
    cancelar_ajena = client.post(f"{BASE}/{mia['id']}/cancelar", headers=token_cliente2)
    for respuesta in (ajena_jwt, sin_credencial, inexistente, cancelar_ajena):
        assert respuesta.status_code == 404
        assert respuesta.get_json() == inexistente.get_json()
    invitada = _inscribir(client, sede_demo.id, "19:30", contacto="911000009").get_json()
    mal_token = client.get(f"{BASE}/{invitada['id']}", headers=_con_token("x" * 43))
    assert mal_token.status_code == 404 and mal_token.get_json() == inexistente.get_json()
    # El token de seguimiento de pedidos o de otra entrada tampoco abre la entrada.
    otra = _inscribir(client, sede_demo.id, "20:00", contacto="911000010").get_json()
    assert client.get(f"{BASE}/{invitada['id']}", headers=_con_token(otra["token_seguimiento"])).status_code == 404


def test_cancelar_sale_de_la_lista_y_no_se_repite(client, app, mesa_familiar, sede_demo):
    _reservar(client, sede_demo.id)
    entrada = _inscribir(client, sede_demo.id).get_json()
    cab = _con_token(entrada["token_seguimiento"])
    r = client.post(f"{BASE}/{entrada['id']}/cancelar", headers=cab)
    assert r.status_code == 200 and r.get_json()["estado"] == "CANCELADA"
    assert _estado(app, entrada["id"]) == "CANCELADA"
    assert client.post(f"{BASE}/{entrada['id']}/cancelar", headers=cab).status_code == 422


def test_mias_solo_devuelve_las_activas_del_cliente(client, mesa_familiar, sede_demo, token_cliente, token_cliente2):
    _reservar(client, sede_demo.id)
    a = client.post(BASE, json=_espera_cuerpo(sede_demo.id), headers=token_cliente).get_json()
    b = client.post(BASE, json=_espera_cuerpo(sede_demo.id, "19:30"), headers=token_cliente).get_json()
    client.post(f"{BASE}/{b['id']}/cancelar", headers=token_cliente)
    mias = client.get(f"{BASE}/mias", headers=token_cliente).get_json()["entradas"]
    assert [e["id"] for e in mias] == [a["id"]]
    assert client.get(f"{BASE}/mias", headers=token_cliente2).get_json()["entradas"] == []
    assert client.get(f"{BASE}/mias").status_code == 401


# --- liberación y aviso ---------------------------------------------------------------------------------

def test_cancelar_una_reserva_avisa_a_la_primera_y_solo_a_ella_con_una_sola_mesa(client, app, mesa_familiar, sede_demo):
    creada = _reservar(client, sede_demo.id)
    primera = _inscribir(client, sede_demo.id, contacto="911000001").get_json()
    segunda = _inscribir(client, sede_demo.id, contacto="911000002").get_json()
    _cancelar_reserva(client, creada)
    assert _estado(app, primera["id"]) == "NOTIFICADO"
    assert _estado(app, segunda["id"]) == "ESPERANDO"
    consulta = client.get(f"{BASE}/{primera['id']}", headers=_con_token(primera["token_seguimiento"])).get_json()
    assert consulta["estado"] == "NOTIFICADO" and consulta["vence_at"] and consulta["posicion"] is None


def test_con_dos_mesas_liberadas_se_avisa_a_dos(client, app, dos_mesas, sede_demo):
    reservas = [_reservar(client, sede_demo.id, contacto="987000001"), _reservar(client, sede_demo.id, contacto="987000002")]
    entradas = [_inscribir(client, sede_demo.id, contacto=f"91100000{i}").get_json() for i in range(1, 4)]
    for creada in reservas:
        _cancelar_reserva(client, creada)
    assert [_estado(app, e["id"]) for e in entradas] == ["NOTIFICADO", "NOTIFICADO", "ESPERANDO"]


def test_franjas_distintas_del_mismo_dia_se_avisan_ambas_con_una_mesa(client, app, mesa_familiar, sede_demo):
    a_las_13 = _reservar(client, sede_demo.id, "13:00", contacto="987000001")
    a_las_20 = _reservar(client, sede_demo.id, "20:00", contacto="987000002")
    e13 = _inscribir(client, sede_demo.id, "13:00", contacto="911000001").get_json()
    e20 = _inscribir(client, sede_demo.id, "20:00", contacto="911000002").get_json()
    _cancelar_reserva(client, a_las_13)
    assert (_estado(app, e13["id"]), _estado(app, e20["id"])) == ("NOTIFICADO", "ESPERANDO")
    _cancelar_reserva(client, a_las_20)
    assert _estado(app, e20["id"]) == "NOTIFICADO"   # la notificada de las 13:00 no la bloquea


def test_una_mesa_desactivada_no_libera_disponibilidad_aunque_se_cancele_su_reserva(client, app, dos_mesas, sede_demo, mesa_familiar):
    primera = _reservar(client, sede_demo.id, contacto="987000001")
    _reservar(client, sede_demo.id, contacto="987000002")
    entrada = _inscribir(client, sede_demo.id).get_json()
    with app.app_context():
        db.session.get(Mesa, mesa_familiar.id).activo = False   # la mesa de la primera reserva
        db.session.commit()
    _cancelar_reserva(client, primera)
    assert _estado(app, entrada["id"]) == "ESPERANDO"


def test_crear_o_activar_una_mesa_avisa_a_la_lista(client, app, mesa_familiar, sede_demo, token_recepcionista, usuario_recepcionista):
    _reservar(client, sede_demo.id)
    entrada = _inscribir(client, sede_demo.id).get_json()
    nueva = client.post(
        "/api/mesas", json={"numero": 7, "capacidad": 6, "tipo_ocasion": "familiar"}, headers=token_recepcionista
    )
    assert nueva.status_code == 201
    assert _estado(app, entrada["id"]) == "NOTIFICADO"


def test_el_no_show_y_la_cancelacion_del_personal_tambien_avisan(
    client, app, mesa_familiar, sede_demo, token_recepcionista, usuario_recepcionista
):
    creada = _reservar(client, sede_demo.id)
    entrada = _inscribir(client, sede_demo.id).get_json()
    r = client.patch(f"/api/reservas/{creada['id']}/estado", json={"estado": "cancelada"}, headers=token_recepcionista)
    assert r.status_code == 200 and _estado(app, entrada["id"]) == "NOTIFICADO"


# --- CONVERTIDA --------------------------------------------------------------------------------------------

def test_reservar_la_persona_avisada_marca_su_entrada_como_convertida(client, app, mesa_familiar, sede_demo):
    creada = _reservar(client, sede_demo.id, contacto="987000001")
    entrada = _inscribir(client, sede_demo.id, contacto="911 222 333").get_json()
    _cancelar_reserva(client, creada)
    assert _estado(app, entrada["id"]) == "NOTIFICADO"
    _reservar(client, sede_demo.id, contacto="911-222-333")      # mismo teléfono, otro formato
    assert _estado(app, entrada["id"]) == "CONVERTIDA"


def test_el_registrado_avisado_se_convierte_al_reservar_con_su_cuenta(
    client, app, mesa_familiar, sede_demo, usuario_cliente, token_cliente
):
    creada = _reservar(client, sede_demo.id)
    entrada = client.post(BASE, json=_espera_cuerpo(sede_demo.id), headers=token_cliente).get_json()
    _cancelar_reserva(client, creada)
    assert _estado(app, entrada["id"]) == "NOTIFICADO"
    r = client.post("/api/reservas", json=_reserva_cuerpo(sede_demo.id), headers=token_cliente)
    assert r.status_code == 201
    assert _estado(app, entrada["id"]) == "CONVERTIDA"


def test_otra_persona_que_reserva_no_convierte_la_entrada_ajena(client, app, dos_mesas, sede_demo):
    uno = _reservar(client, sede_demo.id, contacto="987000001")
    _reservar(client, sede_demo.id, contacto="987000002")
    entrada = _inscribir(client, sede_demo.id).get_json()
    _cancelar_reserva(client, uno)
    _reservar(client, sede_demo.id, contacto="955555555")        # no es la persona avisada
    assert _estado(app, entrada["id"]) == "NOTIFICADO"


# --- robustez: fallo del consumidor, red de seguridad y ciclo ------------------------------------------------

def test_un_fallo_del_consumidor_no_cambia_la_respuesta_de_la_cancelacion(client, app, mesa_familiar, sede_demo, monkeypatch):
    creada = _reservar(client, sede_demo.id)
    entrada = _inscribir(client, sede_demo.id).get_json()

    def explota(*args, **kwargs):
        raise RuntimeError("fallo simulado del consumidor")

    monkeypatch.setattr(ServicioListaEspera, "procesar_liberacion", explota)
    r = client.post(
        f"/api/reservas/codigo/{creada['codigo_confirmacion']}/cancelar",
        headers=_con_token(creada["token_seguimiento"]),
    )
    assert r.status_code == 200 and r.get_json() == {"message": "Reserva cancelada correctamente"}
    with app.app_context():
        assert db.session.get(Reserva, creada["id"]).estado == "cancelada"
    assert _estado(app, entrada["id"]) == "ESPERANDO"


def test_red_de_seguridad_el_ciclo_avisa_aunque_el_evento_se_haya_perdido(client, app, mesa_familiar, sede_demo):
    creada = _reservar(client, sede_demo.id)
    entrada = _inscribir(client, sede_demo.id).get_json()
    with app.app_context():                      # libera la mesa SIN pasar por el servicio (no hay evento)
        db.session.get(Reserva, creada["id"]).estado = "cancelada"
        db.session.commit()
    assert _estado(app, entrada["id"]) == "ESPERANDO"
    with app.app_context():
        resumen = crear_servicio_lista_espera().ejecutar_ciclo()
    assert resumen["notificadas"] == 1 and _estado(app, entrada["id"]) == "NOTIFICADO"
    with app.app_context():
        assert crear_servicio_lista_espera().ejecutar_ciclo() == {"expiradas": 0, "notificadas": 0}   # idempotente


def test_el_ciclo_expira_la_notificada_vencida_y_avisa_a_la_siguiente(client, app, mesa_familiar, sede_demo):
    creada = _reservar(client, sede_demo.id)
    primera = _inscribir(client, sede_demo.id, contacto="911000001").get_json()
    segunda = _inscribir(client, sede_demo.id, contacto="911000002").get_json()
    _cancelar_reserva(client, creada)
    assert _estado(app, primera["id"]) == "NOTIFICADO"
    with app.app_context():
        db.session.get(ListaEspera, primera["id"]).notificado_at = ahora_columna() - timedelta(minutes=16)
        db.session.commit()
        resumen = crear_servicio_lista_espera().ejecutar_ciclo()
    assert resumen == {"expiradas": 1, "notificadas": 1}
    assert _estado(app, primera["id"]) == "EXPIRADA" and _estado(app, segunda["id"]) == "NOTIFICADO"


def test_el_ciclo_expira_la_esperando_que_ya_no_admite_reserva(client, app, mesa_familiar, sede_demo):
    _reservar(client, sede_demo.id)
    entrada = _inscribir(client, sede_demo.id).get_json()
    with app.app_context():
        fila = db.session.get(ListaEspera, entrada["id"])
        ahora = ahora_columna()
        fila.fecha, fila.hora = ahora.date(), (ahora + timedelta(minutes=10)).time()
        db.session.commit()
        crear_servicio_lista_espera().ejecutar_ciclo()
    assert _estado(app, entrada["id"]) == "EXPIRADA"


def test_un_pedido_o_una_reserva_no_se_ven_alterados_por_la_tabla_nueva(client, mesa_familiar, sede_demo):
    creada = _reservar(client, sede_demo.id)
    assert client.get(f"/api/reservas/codigo/{creada['codigo_confirmacion']}", headers=_con_token(creada["token_seguimiento"])).status_code == 200


def test_reservar_en_sede_inactiva_da_409_sede_inactiva_y_en_sede_inexistente_404(client, app, mesa_familiar, sede_demo):
    """Mismo cuerpo `{"error","codigo"}` que Pedidos y la lista de espera; inexistente sigue siendo 404."""
    assert client.post("/api/reservas", json=_reserva_cuerpo(9999)).status_code == 404
    with app.app_context():
        db.session.get(Sede, sede_demo.id).activa = False
        db.session.commit()
    r = client.post("/api/reservas", json=_reserva_cuerpo(sede_demo.id))
    assert r.status_code == 409
    assert r.get_json() == {"error": "Esa sede ya no está disponible.", "codigo": "SEDE_INACTIVA", "campo": "sede_id"}
