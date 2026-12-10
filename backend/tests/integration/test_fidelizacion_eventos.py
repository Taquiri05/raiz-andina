"""Fidelización por eventos: acreditar al entregar, idempotencia, mesa, reembolso, nivel y tarea diaria."""
from datetime import timedelta

import pytest

from app.core.domain.tiempo import ahora_columna
from app.core.events import publish
from app.extensions import socketio
from app.models.fidelizacion import CuentaFidelizacion, MovimientoPuntos
from app.models.pedido import Pedido
from app.models.usuario import Usuario
from app.modules.fidelizacion.presentation.jobs import recalcular_niveles


def _entregar(client, pedido_id, token_cocina, token_admin_sede):
    client.post(f"/api/dev/pedidos/{pedido_id}/confirmar-pago")
    url = f"/api/pedidos/{pedido_id}/estado"
    assert client.patch(url, headers=token_cocina, json={"estado": "EN_PREPARACION"}).status_code == 200
    assert client.patch(url, headers=token_cocina, json={"estado": "LISTO"}).status_code == 200
    assert client.patch(url, headers=token_admin_sede, json={"estado": "ENTREGADO"}).status_code == 200


def _cuenta(session, email="cliente@prueba.com"):
    session.expire_all()
    usuario = Usuario.query.filter_by(email=email).one()
    return session.get(CuentaFidelizacion, usuario.id), usuario.id


def _precargar(session, saldo, nivel="BRONCE", email="cliente@prueba.com"):
    usuario = Usuario.query.filter_by(email=email).one()
    session.add(CuentaFidelizacion(usuario_id=usuario.id, saldo_puntos=saldo, puntos_12_meses=saldo,
                                   nivel=nivel, updated_at=ahora_columna()))
    session.commit()
    return usuario.id


def test_entregar_un_pedido_pagado_acredita_los_puntos_una_sola_vez(
    client, session, pedido_pedidos_cliente, token_cocina, token_recepcionista, token_cliente
):
    _entregar(client, pedido_pedidos_cliente.id, token_cocina, token_recepcionista)
    cuenta, usuario_id = _cuenta(session)
    assert cuenta.saldo_puntos == 38 and cuenta.puntos_12_meses == 38 and cuenta.nivel == "BRONCE"  # 38.50 -> 38

    # Un evento repetido (reintento del bus, doble clic) no suma otra vez.
    for _ in range(3):
        publish("pedido_estado_cambiado", {"pedido_id": pedido_pedidos_cliente.id, "codigo": "X", "sede_id": 1,
                                          "estado": "ENTREGADO", "estado_pago": "CONFIRMADO"})
    cuenta, _ = _cuenta(session)
    assert cuenta.saldo_puntos == 38
    assert MovimientoPuntos.query.filter_by(usuario_id=usuario_id, tipo="GANADO").count() == 1

    mi = client.get("/api/fidelizacion/mi-cuenta", headers=token_cliente).get_json()
    assert mi["saldo_puntos"] == 38
    assert client.get("/api/fidelizacion/movimientos", headers=token_cliente).get_json()["items"][0]["tipo"] == "GANADO"


def test_takeaway_del_mozo_no_acredita_puntos_al_titular(
    client, session, pedido_pedidos, token_cocina, token_recepcionista, token_mozo
):
    mozo = Usuario.query.filter_by(email="mozo1@prueba.com").one()
    pedido = session.get(Pedido, pedido_pedidos.id)
    pedido.usuario_id = mozo.id
    pedido.modalidad = "RECOJO"
    pedido.invitado_nombre = "Destinatario del pedido"
    session.commit()

    _entregar(client, pedido.id, token_cocina, token_recepcionista)

    assert pedido.usuario_id == mozo.id and pedido.invitado_nombre == "Destinatario del pedido"
    assert CuentaFidelizacion.query.count() == 0
    assert MovimientoPuntos.query.count() == 0


def test_el_invitado_no_acumula_puntos(client, session, pedido_pedidos, token_cocina, token_recepcionista):
    _entregar(client, pedido_pedidos.id, token_cocina, token_recepcionista)
    assert CuentaFidelizacion.query.count() == 0 and MovimientoPuntos.query.count() == 0


def test_un_pedido_en_mesa_no_acredita_al_entregarse_sino_al_cerrar_la_cuenta(
    client, session, mesa_familiar, platillo_visible, token_mozo, token_cocina, token_cliente
):
    cuenta = client.post("/api/cuentas", headers=token_mozo, json={"mesa_id": mesa_familiar.id}).get_json()
    pedido = client.post(f"/api/cuentas/{cuenta['id']}/pedidos", headers=token_mozo,
                         json={"items": [{"producto_id": platillo_visible.id, "cantidad": 2}]}).get_json()
    client.post(f"/api/pedidos/{pedido['id']}/enviar-cocina", headers=token_mozo)
    url = f"/api/pedidos/{pedido['id']}/estado"
    client.patch(url, headers=token_cocina, json={"estado": "EN_PREPARACION"})
    client.patch(url, headers=token_cocina, json={"estado": "LISTO"})
    client.patch(url, headers=token_mozo, json={"estado": "ENTREGADO"})
    assert MovimientoPuntos.query.count() == 0  # entregar no acredita en mesa

    # Hoy los pedidos en mesa son anónimos: cerrar la cuenta tampoco acredita...
    client.post(f"/api/cuentas/{cuenta['id']}/cierre", headers=token_mozo, json={"metodo": "EFECTIVO"})
    assert MovimientoPuntos.query.count() == 0

    # ...pero queda listo para el día en que el cliente se identifique (evento con usuario_id).
    usuario = Usuario.query.filter_by(email="cliente@prueba.com").one()
    publish("cuenta_cerrada", {"cuenta_id": cuenta["id"], "pedido_ids": [pedido["id"]], "usuario_id": usuario.id})
    publish("cuenta_cerrada", {"cuenta_id": cuenta["id"], "pedido_ids": [pedido["id"]], "usuario_id": usuario.id})
    session.expire_all()
    assert MovimientoPuntos.query.filter_by(usuario_id=usuario.id, tipo="GANADO").one().puntos == 77
    assert client.get("/api/fidelizacion/mi-cuenta", headers=token_cliente).get_json()["saldo_puntos"] == 77


def test_pago_reembolsado_revierte_los_puntos_una_sola_vez(
    client, session, pedido_pedidos_cliente, token_cocina, token_recepcionista
):
    _entregar(client, pedido_pedidos_cliente.id, token_cocina, token_recepcionista)
    for _ in range(2):
        publish("pago_reembolsado", {"pedido_id": pedido_pedidos_cliente.id})
    cuenta, usuario_id = _cuenta(session)
    assert cuenta.saldo_puntos == 0 and cuenta.puntos_12_meses == 0
    tipos = [m.tipo for m in MovimientoPuntos.query.filter_by(usuario_id=usuario_id).order_by(MovimientoPuntos.id)]
    assert tipos == ["GANADO", "REVERTIDO"]


def test_subir_de_nivel_avisa_al_cliente_en_tiempo_real_y_solo_a_el(
    app, client, session, pedido_pedidos_cliente, token_cocina, token_recepcionista, token_cliente, token_cliente2
):
    _precargar(session, 480)
    propio = socketio.test_client(app, auth={"token": token_cliente["Authorization"].split(" ", 1)[1]})
    ajeno = socketio.test_client(app, auth={"token": token_cliente2["Authorization"].split(" ", 1)[1]})
    assert propio.emit("unirse_mi_cuenta", {}, callback=True) == {"ok": True}
    assert ajeno.emit("unirse_mi_cuenta", {}, callback=True) == {"ok": True}
    propio.get_received()
    ajeno.get_received()

    _entregar(client, pedido_pedidos_cliente.id, token_cocina, token_recepcionista)

    recibidos = {e["name"]: e["args"][0] for e in propio.get_received()}
    assert recibidos["nivel_cambiado"] == {"nivel": "PLATA", "nivel_anterior": "BRONCE", "sube": True}
    assert recibidos["puntos_actualizados"]["saldo"] == 518
    assert ajeno.get_received() == []
    assert _cuenta(session)[0].nivel == "PLATA"


def test_no_se_puede_unir_a_la_sala_de_cuenta_sin_ser_cliente(app, token_recepcionista, token_cocina):
    for cabecera in (token_recepcionista, token_cocina):
        cliente = socketio.test_client(app, auth={"token": cabecera["Authorization"].split(" ", 1)[1]})
        assert cliente.emit("unirse_mi_cuenta", {}, callback=True) == {"ok": False}


def test_la_tarea_diaria_baja_el_nivel_cuando_los_puntos_salen_de_los_12_meses(session, token_cliente):
    usuario_id = _precargar(session, 700, "PLATA")
    session.add_all([
        MovimientoPuntos(usuario_id=usuario_id, tipo="GANADO", puntos=600, created_at=ahora_columna() - timedelta(days=500)),
        MovimientoPuntos(usuario_id=usuario_id, tipo="GANADO", puntos=100, created_at=ahora_columna() - timedelta(days=5)),
    ])
    session.commit()
    assert recalcular_niveles() == {"niveles_cambiados": 1, "cupones_vencidos": 0}
    cuenta, _ = _cuenta(session)
    assert cuenta.nivel == "BRONCE" and cuenta.puntos_12_meses == 100 and cuenta.saldo_puntos == 700
    assert recalcular_niveles() == {"niveles_cambiados": 0, "cupones_vencidos": 0}


def test_un_fallo_de_fidelizacion_no_rompe_el_cambio_de_estado_del_pedido(
    client, session, pedido_pedidos_cliente, token_cocina, token_recepcionista, monkeypatch
):
    def roto(*args, **kwargs):
        raise RuntimeError("falla de Fidelización")

    monkeypatch.setattr("app.modules.fidelizacion.application.service.ServicioFidelizacion.acreditar_pedido_entregado", roto)
    client.post(f"/api/dev/pedidos/{pedido_pedidos_cliente.id}/confirmar-pago")
    url = f"/api/pedidos/{pedido_pedidos_cliente.id}/estado"
    client.patch(url, headers=token_cocina, json={"estado": "EN_PREPARACION"})
    client.patch(url, headers=token_cocina, json={"estado": "LISTO"})
    assert client.patch(url, headers=token_recepcionista, json={"estado": "ENTREGADO"}).status_code == 200
    session.expire_all()
    assert session.get(Pedido, pedido_pedidos_cliente.id).estado == "ENTREGADO"
