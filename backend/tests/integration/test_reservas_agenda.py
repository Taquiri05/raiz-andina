"""GET /api/reservas/agenda: reservas de la sede de cualquier día, ordenadas y paginadas en el servidor (RF-RES-08)."""
from datetime import time, timedelta

import pytest

from app.core.domain.tiempo import ahora_columna
from app.models.mesa import Mesa
from app.models.reserva import Reserva

pytestmark = pytest.mark.usefixtures("reloj_13h")

_contador = {"n": 0}


def _reserva(session, mesa, *, dias=0, hora="19:00", estado="confirmada", nombre="Cliente Agenda", codigo=None, sede_id=None):
    _contador["n"] += 1
    h, m = (int(x) for x in hora.split(":"))
    reserva = Reserva(
        cliente_nombre=nombre, cliente_contacto="987654321",
        fecha=ahora_columna().date() + timedelta(days=dias), hora=time(h, m), num_personas=4,
        tipo_ocasion="familiar", estado=estado, codigo_confirmacion=codigo or f"RES-T{_contador['n']:03d}",
        mesa_id=mesa.id, sede_id=sede_id or mesa.sede_id,
    )
    session.add(reserva)
    session.commit()
    return reserva


def _agenda(client, token, **params):
    respuesta = client.get("/api/reservas/agenda", headers=token, query_string=params)
    assert respuesta.status_code == 200, respuesta.get_json()
    return respuesta.get_json()


def _codigos(datos):
    return [r["codigo_confirmacion"] for r in datos["items"]]


def test_por_defecto_empieza_hoy_y_ordena_por_fecha_y_hora(client, session, mesa_familiar, token_recepcionista):
    _reserva(session, mesa_familiar, dias=2, hora="12:00", codigo="RES-D2A1")
    _reserva(session, mesa_familiar, dias=0, hora="21:00", codigo="RES-D0B1")
    _reserva(session, mesa_familiar, dias=1, hora="13:00", codigo="RES-D1A1")
    _reserva(session, mesa_familiar, dias=0, hora="14:00", codigo="RES-D0A1")
    _reserva(session, mesa_familiar, dias=-1, hora="19:00", codigo="RES-AYER")
    datos = _agenda(client, token_recepcionista)
    assert _codigos(datos) == ["RES-D0A1", "RES-D0B1", "RES-D1A1", "RES-D2A1"]
    assert datos["total"] == 4 and datos["page"] == 1 and datos["pages"] == 1


def test_canceladas_van_al_final_de_su_dia(client, session, mesa_familiar, token_recepcionista):
    _reserva(session, mesa_familiar, dias=1, hora="12:00", estado="cancelada", codigo="RES-CAN1")
    _reserva(session, mesa_familiar, dias=1, hora="20:00", codigo="RES-ACT1")
    _reserva(session, mesa_familiar, dias=2, hora="10:00", codigo="RES-OTRO")
    assert _codigos(_agenda(client, token_recepcionista)) == ["RES-ACT1", "RES-CAN1", "RES-OTRO"]


def test_anteriores_lista_las_pasadas_la_mas_reciente_primero(client, session, mesa_familiar, token_recepcionista):
    _reserva(session, mesa_familiar, dias=-3, hora="19:00", codigo="RES-M3A1")
    _reserva(session, mesa_familiar, dias=-1, hora="12:00", codigo="RES-M1A1")
    _reserva(session, mesa_familiar, dias=-1, hora="20:00", codigo="RES-M1B1")
    _reserva(session, mesa_familiar, dias=0, hora="20:00", codigo="RES-HOY1")
    assert _codigos(_agenda(client, token_recepcionista, anteriores="1")) == ["RES-M1B1", "RES-M1A1", "RES-M3A1"]


def test_filtros_de_rango_estado_y_busqueda(client, session, mesa_familiar, token_recepcionista):
    hoy = ahora_columna().date()
    _reserva(session, mesa_familiar, dias=0, codigo="RES-AAAA", nombre="Ana Torres")
    _reserva(session, mesa_familiar, dias=1, codigo="RES-BBBB", nombre="Beto Ruiz", estado="asistio")
    _reserva(session, mesa_familiar, dias=5, codigo="RES-CCCC", nombre="Carla Soto")
    manana = (hoy + timedelta(days=1)).isoformat()
    assert _codigos(_agenda(client, token_recepcionista, desde=manana, hasta=manana)) == ["RES-BBBB"]
    assert _codigos(_agenda(client, token_recepcionista, estado="asistio")) == ["RES-BBBB"]
    assert _codigos(_agenda(client, token_recepcionista, q="torres")) == ["RES-AAAA"]
    assert _codigos(_agenda(client, token_recepcionista, q="ccc")) == ["RES-CCCC"]
    assert _agenda(client, token_recepcionista, q="%")["total"] == 0  # el comodín se trata como texto


def test_paginacion_coherente_con_el_orden(client, session, mesa_familiar, token_recepcionista):
    for i in range(5):
        _reserva(session, mesa_familiar, dias=i, hora="12:00", codigo=f"RES-P{i}00")
    primera = _agenda(client, token_recepcionista, page=1, page_size=2)
    segunda = _agenda(client, token_recepcionista, page=2, page_size=2)
    tercera = _agenda(client, token_recepcionista, page=3, page_size=2)
    assert (primera["total"], primera["pages"]) == (5, 3)
    assert _codigos(primera) + _codigos(segunda) + _codigos(tercera) == [f"RES-P{i}00" for i in range(5)]


def test_incluye_los_datos_que_pide_la_agenda(client, session, mesa_familiar, token_recepcionista):
    _reserva(session, mesa_familiar, dias=0, codigo="RES-FULL")
    fila = _agenda(client, token_recepcionista)["items"][0]
    assert {"id", "codigo_confirmacion", "cliente_nombre", "cliente_contacto", "fecha", "hora", "num_personas", "tipo_ocasion", "estado", "mesa"} <= set(fila)
    assert fila["mesa"]["numero"] == mesa_familiar.numero and fila["cliente_contacto"] == "987654321"


def test_admin_de_sede_solo_ve_su_sede_y_el_super_admin_elige(
    client, session, mesa_familiar, sede_otra, token_recepcionista, token_admin
):
    otra = Mesa(sede_id=sede_otra.id, numero=77, capacidad=6, tipo_ocasion="familiar", activo=True)
    session.add(otra)
    session.commit()
    _reserva(session, mesa_familiar, codigo="RES-SED1")
    _reserva(session, otra, codigo="RES-SED2")
    assert _codigos(_agenda(client, token_recepcionista)) == ["RES-SED1"]
    # Aunque pida otra sede, el ADMIN_SEDE queda forzado a la suya.
    assert _codigos(_agenda(client, token_recepcionista, sede_id=sede_otra.id)) == ["RES-SED1"]
    assert sorted(_codigos(_agenda(client, token_admin))) == ["RES-SED1", "RES-SED2"]
    assert _codigos(_agenda(client, token_admin, sede_id=sede_otra.id)) == ["RES-SED2"]


def test_valida_filtros_y_roles(client, token_recepcionista, token_cliente, token_cocina):
    for params in ({"desde": "ayer"}, {"estado": "inventado"}, {"desde": "2026-12-10", "hasta": "2026-12-01"}):
        respuesta = client.get("/api/reservas/agenda", headers=token_recepcionista, query_string=params)
        assert respuesta.status_code == 422
    assert client.get("/api/reservas/agenda").status_code == 401
    assert client.get("/api/reservas/agenda", headers=token_cliente).status_code == 403
    assert client.get("/api/reservas/agenda", headers=token_cocina).status_code == 403
