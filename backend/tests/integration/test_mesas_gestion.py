"""Gestión de mesas por el Administrador de Sede: alta, edición y desactivación con sus reglas (RF-RES, RN-16)."""
from datetime import time, timedelta

import pytest

from app.core.domain.tiempo import ahora_columna, hoy_lima
from app.models.auditoria import Auditoria
from app.models.mesa import Mesa
from app.models.reserva import Reserva
from app.modules.reservas.domain.reglas import CAPACIDAD_MAXIMA_MESA

pytestmark = pytest.mark.usefixtures("reloj_13h")

_n = {"v": 0}


def _reserva(session, mesa, *, dias=1, hora="19:00", estado="confirmada"):
    _n["v"] += 1
    h, m = (int(x) for x in hora.split(":"))
    reserva = Reserva(
        cliente_nombre="Cliente Mesa", cliente_contacto="987654321",
        fecha=ahora_columna().date() + timedelta(days=dias), hora=time(h, m), num_personas=4,
        tipo_ocasion="familiar", estado=estado, codigo_confirmacion=f"RES-M{_n['v']:03d}",
        mesa_id=mesa.id, sede_id=mesa.sede_id,
    )
    session.add(reserva)
    session.commit()
    return reserva


def _nueva(client, token, numero=31, capacidad=4, tipo="familiar", **extra):
    return client.post("/api/mesas", headers=token, json={"numero": numero, "capacidad": capacidad, "tipo_ocasion": tipo, **extra})


# --- Alta ---------------------------------------------------------------------------------------------------------
def test_el_admin_de_sede_crea_una_mesa_en_su_sede_y_queda_auditada(client, sede_demo, token_recepcionista):
    respuesta = _nueva(client, token_recepcionista, numero=31, capacidad=6)
    assert respuesta.status_code == 201
    mesa = respuesta.get_json()
    assert mesa["sede_id"] == sede_demo.id and mesa["numero"] == 31 and mesa["capacidad"] == 6 and mesa["activo"] is True
    fila = Auditoria.query.filter_by(entidad="mesa", accion="CREAR", entidad_id=mesa["id"]).one()
    assert fila.sede_id == sede_demo.id


def test_numero_duplicado_en_la_misma_sede_da_409_pero_se_permite_en_otra(client, mesa_familiar, sede_otra, token_recepcionista, token_admin):
    duplicada = _nueva(client, token_recepcionista, numero=mesa_familiar.numero)
    assert duplicada.status_code == 409 and duplicada.get_json()["campo"] == "numero"
    assert "número" in duplicada.get_json()["error"].lower()
    otra_sede = _nueva(client, token_admin, numero=mesa_familiar.numero, sede_id=sede_otra.id)
    assert otra_sede.status_code == 201 and otra_sede.get_json()["sede_id"] == sede_otra.id


@pytest.mark.parametrize("capacidad", [0, -1, CAPACIDAD_MAXIMA_MESA + 1, 999])
def test_la_capacidad_debe_estar_entre_1_y_el_maximo(client, token_recepcionista, capacidad):
    assert _nueva(client, token_recepcionista, capacidad=capacidad).status_code == 400
    assert _nueva(client, token_recepcionista, numero=32, capacidad=CAPACIDAD_MAXIMA_MESA).status_code == 201
    assert _nueva(client, token_recepcionista, numero=33, capacidad=1).status_code == 201


def test_solo_administradores_gestionan_mesas(client, token_cliente, token_cocina, token_mozo):
    for token in (token_cliente, token_cocina, token_mozo):
        assert _nueva(client, token).status_code == 403
    assert client.post("/api/mesas", json={"numero": 1, "capacidad": 2, "tipo_ocasion": "familiar"}).status_code == 401


# --- Alcance por sede ---------------------------------------------------------------------------------------------
def test_un_admin_no_edita_ni_desactiva_mesas_de_otra_sede(client, mesa_familiar, token_admin_sede2):
    assert client.put(f"/api/mesas/{mesa_familiar.id}", headers=token_admin_sede2, json={"capacidad": 4}).status_code == 404
    assert client.patch(f"/api/mesas/{mesa_familiar.id}/estado", headers=token_admin_sede2, json={"activo": False}).status_code == 404


def test_el_listado_de_admin_incluye_las_inactivas_solo_si_se_pide(client, session, mesa_familiar, token_recepcionista):
    assert client.patch(f"/api/mesas/{mesa_familiar.id}/estado", headers=token_recepcionista, json={"activo": False}).status_code == 200
    activas = client.get("/api/mesas", headers=token_recepcionista).get_json()
    todas = client.get("/api/mesas?todas=1", headers=token_recepcionista).get_json()
    assert mesa_familiar.id not in [m["id"] for m in activas]
    assert mesa_familiar.id in [m["id"] for m in todas]


# --- Edición ------------------------------------------------------------------------------------------------------
def test_edita_capacidad_y_numero_con_auditoria_y_rechaza_duplicados(client, mesa_familiar, mesa_romantica, token_recepcionista):
    ok = client.put(f"/api/mesas/{mesa_familiar.id}", headers=token_recepcionista, json={"capacidad": 8})
    assert ok.status_code == 200 and ok.get_json()["capacidad"] == 8
    assert Auditoria.query.filter_by(entidad="mesa", accion="EDITAR", entidad_id=mesa_familiar.id).count() == 1
    duplicado = client.put(f"/api/mesas/{mesa_familiar.id}", headers=token_recepcionista, json={"numero": mesa_romantica.numero})
    assert duplicado.status_code == 409 and duplicado.get_json()["campo"] == "numero"
    fuera = client.put(f"/api/mesas/{mesa_familiar.id}", headers=token_recepcionista, json={"capacidad": CAPACIDAD_MAXIMA_MESA + 1})
    assert fuera.status_code == 400


def test_no_se_reduce_la_capacidad_con_reserva_futura_pero_si_se_amplia(client, session, mesa_familiar, token_recepcionista):
    _reserva(session, mesa_familiar, dias=2)
    reducir = client.put(f"/api/mesas/{mesa_familiar.id}", headers=token_recepcionista, json={"capacidad": 2})
    assert reducir.status_code == 409 and reducir.get_json()["codigo"] == "MESA_CON_RESERVAS"
    assert "reserva" in reducir.get_json()["error"].lower()
    assert client.put(f"/api/mesas/{mesa_familiar.id}", headers=token_recepcionista, json={"capacidad": 10}).status_code == 200
    session.expire_all()
    assert session.get(Mesa, mesa_familiar.id).capacidad == 10


def test_no_se_reduce_la_capacidad_con_cuenta_abierta(client, mesa_familiar, token_recepcionista, token_mozo):
    assert client.post("/api/cuentas", headers=token_mozo, json={"mesa_id": mesa_familiar.id}).status_code == 201
    reducir = client.put(f"/api/mesas/{mesa_familiar.id}", headers=token_recepcionista, json={"capacidad": 2})
    assert reducir.status_code == 409 and reducir.get_json()["codigo"] == "MESA_EN_USO"


# --- Desactivar / reactivar ----------------------------------------------------------------------------------------
def test_desactivar_con_reserva_futura_confirmada_o_pendiente_da_409_y_no_cambia_nada(client, session, mesa_familiar, token_recepcionista):
    pendiente = _reserva(session, mesa_familiar, dias=1, estado="pendiente")
    respuesta = client.patch(f"/api/mesas/{mesa_familiar.id}/estado", headers=token_recepcionista, json={"activo": False})
    assert respuesta.status_code == 409 and respuesta.get_json()["codigo"] == "MESA_CON_RESERVAS"
    assert pendiente.codigo_confirmacion in respuesta.get_json()["error"]
    session.expire_all()
    assert session.get(Mesa, mesa_familiar.id).activo is True


def test_desactivar_con_cuenta_abierta_da_409(client, mesa_familiar, token_recepcionista, token_mozo):
    client.post("/api/cuentas", headers=token_mozo, json={"mesa_id": mesa_familiar.id})
    respuesta = client.patch(f"/api/mesas/{mesa_familiar.id}/estado", headers=token_recepcionista, json={"activo": False})
    assert respuesta.status_code == 409 and respuesta.get_json()["codigo"] == "MESA_EN_USO"


def test_reservas_pasadas_canceladas_o_ya_atendidas_no_impiden_desactivar(client, session, mesa_familiar, token_recepcionista):
    _reserva(session, mesa_familiar, dias=-2, estado="confirmada")
    _reserva(session, mesa_familiar, dias=3, estado="cancelada")
    _reserva(session, mesa_familiar, dias=0, hora="09:00", estado="confirmada")  # hoy, antes de las 13:00 (reloj fijo)
    assert client.patch(f"/api/mesas/{mesa_familiar.id}/estado", headers=token_recepcionista, json={"activo": False}).status_code == 200
    fila = Auditoria.query.filter_by(entidad="mesa", accion="EDITAR", entidad_id=mesa_familiar.id).one()
    assert fila.datos_despues["activo"] is False


def test_reactivar_vuelve_a_ofrecer_la_mesa_y_audita(client, session, mesa_familiar, token_recepcionista):
    client.patch(f"/api/mesas/{mesa_familiar.id}/estado", headers=token_recepcionista, json={"activo": False})
    assert client.patch(f"/api/mesas/{mesa_familiar.id}/estado", headers=token_recepcionista, json={"activo": True}).status_code == 200
    assert Auditoria.query.filter_by(entidad="mesa", accion="EDITAR", entidad_id=mesa_familiar.id).count() == 2


# --- Asignación automática ----------------------------------------------------------------------------------------
def _reservar(client, sede_id, dias=3):
    return client.post("/api/reservas", json={
        "sede_id": sede_id, "cliente_nombre": "Pedro Rojas", "cliente_contacto": "912345678",
        "fecha": str(hoy_lima() + timedelta(days=dias)), "hora": "19:00", "num_personas": 4, "tipo_ocasion": "familiar",
    })


def test_la_asignacion_automatica_ignora_las_mesas_desactivadas(client, sede_demo, mesa_familiar, token_recepcionista):
    segunda = _nueva(client, token_recepcionista, numero=88, capacidad=6).get_json()
    assert client.patch(f"/api/mesas/{mesa_familiar.id}/estado", headers=token_recepcionista, json={"activo": False}).status_code == 200
    reserva = _reservar(client, sede_demo.id)
    assert reserva.status_code == 201
    assert reserva.get_json()["mesa"]["numero"] == segunda["numero"]  # nunca la mesa desactivada


def test_con_la_unica_mesa_desactivada_no_se_ofrece_ni_se_reserva(client, sede_demo, mesa_familiar, token_recepcionista):
    assert client.patch(f"/api/mesas/{mesa_familiar.id}/estado", headers=token_recepcionista, json={"activo": False}).status_code == 200
    sin_mesa = _reservar(client, sede_demo.id)
    assert sin_mesa.status_code == 409
    disponibilidad = client.get("/api/reservas/disponibilidad", query_string={
        "sede_id": sede_demo.id, "fecha": str(hoy_lima() + timedelta(days=3)), "hora": "19:00", "num_personas": 4, "tipo_ocasion": "familiar",
    })
    assert disponibilidad.get_json()["disponible"] is False
    client.patch(f"/api/mesas/{mesa_familiar.id}/estado", headers=token_recepcionista, json={"activo": True})
    assert _reservar(client, sede_demo.id).status_code == 201
