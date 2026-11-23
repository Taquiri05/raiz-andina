"""Aislamiento por sede de Mesas y Reservas (ESC-09)."""
from datetime import date, time, timedelta

from app.models.mesa import Mesa
from app.models.reserva import Reserva
from app.core.domain.tiempo import hoy_lima


def _reserva(mesa):
    return Reserva(
        sede_id=mesa.sede_id,
        mesa_id=mesa.id,
        cliente_nombre="Reserva de prueba",
        cliente_contacto="999888777",
        fecha=hoy_lima() + timedelta(days=3),
        hora=time(19, 0),
        num_personas=4,
        tipo_ocasion="familiar",
        estado="pendiente",
        codigo_confirmacion="POLL-SEDE-01",
    )


def test_admin_sede_solo_lista_mesas_y_reservas_de_su_sede(
    client,
    session,
    mesa_familiar,
    sede_otra,
    token_recepcionista,
    token_admin_sede2,
):
    mesa_otra = Mesa(
        sede_id=sede_otra.id,
        numero=1,
        capacidad=4,
        tipo_ocasion="familiar",
        activo=True,
    )
    session.add_all([mesa_otra, _reserva(session.get(Mesa, mesa_familiar.id))])
    session.commit()

    propias = client.get("/api/mesas", headers=token_recepcionista)
    ajenas = client.get("/api/mesas", headers=token_admin_sede2)
    assert [mesa["id"] for mesa in propias.get_json()] == [mesa_familiar.id]
    assert [mesa["id"] for mesa in ajenas.get_json()] == [mesa_otra.id]

    reservas_propias = client.get("/api/reservas", headers=token_recepcionista)
    reservas_ajenas = client.get("/api/reservas", headers=token_admin_sede2)
    assert len(reservas_propias.get_json()) == 1
    assert reservas_ajenas.get_json() == []


def test_admin_sede_no_puede_operar_mesa_ni_reserva_de_otra_sede(
    client,
    session,
    mesa_familiar,
    token_admin_sede2,
):
    mesa = session.get(Mesa, mesa_familiar.id)
    reserva = _reserva(mesa)
    session.add(reserva)
    session.commit()

    mesa_ajena = client.patch(
        f"/api/mesas/{mesa.id}/estado",
        headers=token_admin_sede2,
        json={"activo": False},
    )
    reserva_ajena = client.patch(
        f"/api/reservas/{reserva.id}/estado",
        headers=token_admin_sede2,
        json={"estado": "confirmada"},
    )
    assert mesa_ajena.status_code == 404
    assert reserva_ajena.status_code == 404


def test_reservas_publicas_exigen_sede_en_espanol(client):
    datos = {
        "cliente_nombre": "Sin sede",
        "cliente_contacto": "999888777",
        "fecha": str(hoy_lima() + timedelta(days=3)),
        "hora": "19:00",
        "num_personas": 4,
        "tipo_ocasion": "familiar",
    }
    crear = client.post("/api/reservas", json=datos)
    disponibilidad = client.get(
        "/api/reservas/disponibilidad",
        query_string={
            "fecha": datos["fecha"],
            "hora": datos["hora"],
            "tipo_ocasion": datos["tipo_ocasion"],
            "num_personas": datos["num_personas"],
        },
    )
    assert crear.status_code == 400
    assert disponibilidad.status_code == 400
    assert crear.get_json() == {"error": "Debe indicar la sede.", "campo": "sede_id"}
    assert disponibilidad.get_json() == {
        "error": "Debe indicar la sede.",
        "campo": "sede_id",
    }
