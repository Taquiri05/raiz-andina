"""GET /api/admin/dashboard: aislamiento por sede y definición de ingresos (Clean 6.69)."""
from datetime import timedelta
from decimal import Decimal

from app.core.domain.tiempo import ahora_columna
from app.models.pedido import Pedido
from app.models.pago import Pago
from app.models.reserva import Reserva


def _reserva(session, mesa, sede_id, codigo):
    session.add(Reserva(
        cliente_nombre="C", cliente_contacto="987654321", fecha=ahora_columna().date(),
        hora=ahora_columna().time(), num_personas=2, tipo_ocasion="familiar", estado="confirmada",
        codigo_confirmacion=codigo, mesa_id=mesa.id, sede_id=sede_id,
    ))
    session.commit()


def _pedido(session, sede_id, *, estado, pago, total, modalidad="RECOJO", mesa_id=None):
    fecha = ahora_columna() - timedelta(seconds=1)
    pedido = Pedido(
        codigo=Pedido.generar_codigo(), sede_id=sede_id, invitado_nombre="Inv", invitado_telefono="987654321",
        invitado_email="i@prueba.com", modalidad=modalidad, mesa_id=mesa_id, estado=estado, estado_pago=pago,
        subtotal=Decimal(total), descuento=0, costo_delivery=0, total=Decimal(total),
        estado_cambiado_at=fecha, created_at=fecha,
    )
    session.add(pedido)
    session.flush()
    if pago == "CONFIRMADO":
        session.add(Pago(pedido_id=pedido.id, metodo="TARJETA", monto=Decimal(total), estado="CONFIRMADO", confirmado_at=fecha))
    session.commit()


def test_admin_sede_no_cuenta_reservas_de_otra_sede(
    client, session, sede_demo, sede_otra, mesa_familiar, token_recepcionista, usuario_recepcionista
):
    _reserva(session, mesa_familiar, sede_demo.id, "POLL-A0001")
    _reserva(session, mesa_familiar, sede_otra.id, "POLL-B0001")
    _reserva(session, mesa_familiar, sede_otra.id, "POLL-B0002")
    cuerpo = client.get("/api/admin/dashboard", headers=token_recepcionista).get_json()
    assert cuerpo["reservas_hoy"] == 1


def test_admin_sede_no_puede_elegir_otra_sede_por_parametro(
    client, session, sede_demo, sede_otra, mesa_familiar, token_recepcionista, usuario_recepcionista
):
    _reserva(session, mesa_familiar, sede_demo.id, "POLL-A0001")
    _reserva(session, mesa_familiar, sede_otra.id, "POLL-B0001")
    respuesta = client.get(f"/api/admin/dashboard?sede_id={sede_otra.id}", headers=token_recepcionista)
    assert respuesta.get_json()["reservas_hoy"] == 1  # la sede sale del token, no de la consulta


def test_super_admin_ve_el_global_o_la_sede_indicada(
    client, session, sede_demo, sede_otra, mesa_familiar, token_admin, usuario_admin
):
    _reserva(session, mesa_familiar, sede_demo.id, "POLL-A0001")
    _reserva(session, mesa_familiar, sede_otra.id, "POLL-B0001")
    _reserva(session, mesa_familiar, sede_otra.id, "POLL-B0002")
    assert client.get("/api/admin/dashboard", headers=token_admin).get_json()["reservas_hoy"] == 3
    uno = client.get(f"/api/admin/dashboard?sede_id={sede_otra.id}", headers=token_admin).get_json()
    assert uno["reservas_hoy"] == 2
    assert client.get("/api/admin/dashboard?sede_id=abc", headers=token_admin).status_code == 400


def test_pedido_en_mesa_abierto_no_suma_y_el_pagado_si(
    client, session, sede_demo, mesa_familiar, token_recepcionista, usuario_recepcionista
):
    _pedido(session, sede_demo.id, estado="EN_PREPARACION", pago="PENDIENTE", total="45.00",
            modalidad="EN_MESA", mesa_id=mesa_familiar.id)
    abierto = client.get("/api/admin/dashboard", headers=token_recepcionista).get_json()
    assert abierto["pedidos_hoy"] == 0 and abierto["ingresos_estimados"] == 0.0
    _pedido(session, sede_demo.id, estado="ENTREGADO", pago="CONFIRMADO", total="30.00")
    pagado = client.get("/api/admin/dashboard", headers=token_recepcionista).get_json()
    assert pagado["ingresos_estimados"] == 30.0
