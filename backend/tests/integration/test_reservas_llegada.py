"""HU-39: marcar Asistió / No-show, mesa Ocupada y cancelación automática por tolerancia."""
from datetime import timedelta

import pytest

from app.core.domain.tiempo import ahora_columna
from app.models.mesa import Mesa
from app.models.parametro import Parametro
from app.models.reserva import Reserva
from app.modules.reservas.presentation.jobs import cancelar_reservas_no_show


pytestmark = pytest.mark.usefixtures("reloj_13h")


def _reserva(session, mesa, *, estado="confirmada", minutos_desde_hora=-30, dias=0, codigo="POLL-LLEG1"):
    ahora = ahora_columna()
    hora = (ahora + timedelta(minutes=minutos_desde_hora)).time().replace(microsecond=0)
    reserva = Reserva(
        cliente_nombre="Cliente Llegada", cliente_contacto="987654321",
        fecha=ahora.date() + timedelta(days=dias), hora=hora, num_personas=4,
        tipo_ocasion="familiar", estado=estado, codigo_confirmacion=codigo,
        mesa_id=mesa.id, sede_id=mesa.sede_id,
    )
    session.add(reserva)
    session.commit()
    return reserva


def test_asistio_pasa_la_reserva_y_ocupa_la_mesa(client, session, mesa_familiar, token_recepcionista):
    reserva = _reserva(session, mesa_familiar)
    respuesta = client.post(f"/api/reservas/{reserva.id}/asistio", headers=token_recepcionista)
    assert respuesta.status_code == 200 and respuesta.get_json()["estado"] == "asistio"
    session.expire_all()
    assert session.get(Mesa, mesa_familiar.id).estado == "OCUPADA"


def test_asistio_por_patch_estado_tambien_ocupa_la_mesa(client, session, mesa_familiar, token_recepcionista):
    reserva = _reserva(session, mesa_familiar)
    respuesta = client.patch(
        f"/api/reservas/{reserva.id}/estado", json={"estado": "asistio"}, headers=token_recepcionista
    )
    assert respuesta.status_code == 200
    session.expire_all()
    assert session.get(Mesa, mesa_familiar.id).estado == "OCUPADA"


def test_asistio_con_la_mesa_ocupada_devuelve_409(client, session, mesa_familiar, token_recepcionista):
    reserva = _reserva(session, mesa_familiar)
    session.get(Mesa, mesa_familiar.id).estado = "OCUPADA"
    session.commit()
    respuesta = client.post(f"/api/reservas/{reserva.id}/asistio", headers=token_recepcionista)
    assert respuesta.status_code == 409 and "ocupada" in respuesta.get_json()["error"]


def test_asistio_solo_el_dia_de_la_reserva_y_desde_confirmada(client, session, mesa_familiar, token_recepcionista):
    manana = _reserva(session, mesa_familiar, dias=1, codigo="POLL-LLEG2")
    assert client.post(f"/api/reservas/{manana.id}/asistio", headers=token_recepcionista).status_code == 422
    pendiente = _reserva(session, mesa_familiar, estado="pendiente", codigo="POLL-LLEG3")
    assert client.post(f"/api/reservas/{pendiente.id}/asistio", headers=token_recepcionista).status_code == 422


def test_no_show_cancela_la_reserva_y_no_ocupa_la_mesa(client, session, mesa_familiar, token_recepcionista):
    reserva = _reserva(session, mesa_familiar)
    respuesta = client.post(f"/api/reservas/{reserva.id}/no-show", headers=token_recepcionista)
    assert respuesta.status_code == 200 and respuesta.get_json()["estado"] == "cancelada"
    session.expire_all()
    assert session.get(Mesa, mesa_familiar.id).estado == "LIBRE"
    assert client.post(f"/api/reservas/{reserva.id}/no-show", headers=token_recepcionista).status_code == 422


def test_otra_sede_no_puede_marcar_la_llegada(client, session, mesa_familiar, token_admin_sede2):
    reserva = _reserva(session, mesa_familiar)
    assert client.post(f"/api/reservas/{reserva.id}/asistio", headers=token_admin_sede2).status_code == 404
    assert client.post(f"/api/reservas/{reserva.id}/no-show", headers=token_admin_sede2).status_code == 404


def test_cliente_y_cocina_no_pueden_marcar_la_llegada(client, session, mesa_familiar, token_cliente, token_cocina):
    reserva = _reserva(session, mesa_familiar)
    for cabecera in (token_cliente, token_cocina):
        assert client.post(f"/api/reservas/{reserva.id}/asistio", headers=cabecera).status_code == 403
    assert client.post(f"/api/reservas/{reserva.id}/asistio").status_code == 401


def test_tolerancia_cancela_solo_las_reservas_vencidas(app, session, mesa_familiar):
    vencida = _reserva(session, mesa_familiar, minutos_desde_hora=-20, codigo="POLL-VENC1")
    en_tolerancia = _reserva(session, mesa_familiar, minutos_desde_hora=-5, codigo="POLL-VENC2")
    futura = _reserva(session, mesa_familiar, minutos_desde_hora=60, codigo="POLL-VENC3")
    llegada = _reserva(session, mesa_familiar, estado="asistio", minutos_desde_hora=-60, codigo="POLL-VENC4")

    assert cancelar_reservas_no_show() == 1

    session.expire_all()
    estados = {r.codigo_confirmacion: session.get(Reserva, r.id).estado for r in (vencida, en_tolerancia, futura, llegada)}
    assert estados == {
        "POLL-VENC1": "cancelada", "POLL-VENC2": "confirmada",
        "POLL-VENC3": "confirmada", "POLL-VENC4": "asistio",
    }
    assert cancelar_reservas_no_show() == 0


def test_la_tolerancia_sale_del_parametro(app, session, mesa_familiar):
    session.add(Parametro(sede_id=None, clave="reserva_tolerancia_min", valor="30"))
    session.commit()
    reserva = _reserva(session, mesa_familiar, minutos_desde_hora=-20)
    assert cancelar_reservas_no_show() == 0
    assert session.get(Reserva, reserva.id).estado == "confirmada"


def test_el_listado_del_dia_incluye_personas_y_mesa_y_lo_ve_el_mozo(
    client, session, mesa_familiar, token_recepcionista
):
    _reserva(session, mesa_familiar)
    hoy = ahora_columna().date().isoformat()
    lista = client.get(f"/api/reservas?fecha={hoy}", headers=token_recepcionista).get_json()
    assert lista[0]["num_personas"] == 4 and lista[0]["mesa"]["numero"] == mesa_familiar.numero
