"""Inventario dentro de la UoW de Pagos (ESC-13 y ESC-15)."""
from decimal import Decimal

from app.models.incidente_inventario import IncidenteInventario
from app.models.insumo import Insumo
from app.models.movimiento_inventario import MovimientoInventario
from app.models.pago import Pago
from app.models.receta import Receta
from app.extensions import socketio
from app.services import pago_service


def _configurar_receta(session, producto_id, sede_id, stock, cantidad_receta):
    insumo = Insumo(
        sede_id=sede_id,
        nombre=f"Insumo {producto_id}",
        unidad="KG",
        stock_actual=Decimal(str(stock)),
        stock_minimo=Decimal("1"),
    )
    session.add(insumo)
    session.flush()
    session.add(
        MovimientoInventario(
            insumo_id=insumo.id,
            tipo="ENTRADA",
            cantidad=Decimal(str(stock)),
            stock_resultante=Decimal(str(stock)),
            motivo="Stock inicial de prueba",
        )
    )
    session.add(Receta(producto_id=producto_id, insumo_id=insumo.id, cantidad=Decimal(str(cantidad_receta))))
    session.commit()
    return insumo.id


def _pago_pendiente(session, pedido_id, externo):
    pago = Pago(
        pedido_id=pedido_id,
        metodo="TARJETA",
        monto=Decimal("38.50"),
        estado="PENDIENTE",
        mp_payment_id=externo,
    )
    session.add(pago)
    session.commit()
    return pago.id


def test_confirmacion_descuenta_stock_una_sola_vez_en_la_uow(app, session, pedido_pedidos, platillo_visible):
    with app.app_context():
        insumo_id = _configurar_receta(session, platillo_visible.id, pedido_pedidos.sede_id, "5", "2")
        pago_id = _pago_pendiente(session, pedido_pedidos.id, "mp_stock_idempotente")

        primero = pago_service._aplicar_estado_pago_verificado(
            "mp_stock_idempotente", {"encontrado": True, "exitoso": True}
        )
        segundo = pago_service._aplicar_estado_pago_verificado(
            "mp_stock_idempotente", {"encontrado": True, "exitoso": True}
        )

        insumo = session.get(Insumo, insumo_id)
        salidas = MovimientoInventario.query.filter_by(
            insumo_id=insumo_id, pedido_id=pedido_pedidos.id, tipo="SALIDA_VENTA"
        ).all()
        assert primero["estado"] == "CONFIRMADO"
        assert segundo["idempotente"] is True
        assert session.get(Pago, pago_id).estado == "CONFIRMADO"
        assert insumo.stock_actual == Decimal("3.000")
        assert len(salidas) == 1
        assert insumo.stock_actual == Decimal("0") + sum(
            (movimiento.cantidad for movimiento in MovimientoInventario.query.filter_by(insumo_id=insumo_id).all()),
            Decimal("0"),
        )


def test_insumo_desactivado_no_descuenta_no_bloquea_ni_alerta(app, session, pedido_pedidos, platillo_visible):
    with app.app_context():
        insumo_id = _configurar_receta(session, platillo_visible.id, pedido_pedidos.sede_id, "0", "2")
        session.get(Insumo, insumo_id).activo = False
        session.commit()
        pago_id = _pago_pendiente(session, pedido_pedidos.id, "mp_insumo_inactivo")

        resultado = pago_service._aplicar_estado_pago_verificado(
            "mp_insumo_inactivo", {"encontrado": True, "exitoso": True}
        )

        assert resultado["estado"] == "CONFIRMADO"
        assert session.get(Pago, pago_id).estado == "CONFIRMADO"
        assert IncidenteInventario.query.filter_by(pago_id=pago_id).count() == 0
        assert MovimientoInventario.query.filter_by(insumo_id=insumo_id, tipo="SALIDA_VENTA").count() == 0
        assert session.get(Insumo, insumo_id).stock_actual == Decimal("0")


def test_stock_faltante_despues_del_cobro_crea_incidente_sin_perder_pago(
    app, session, pedido_pedidos, platillo_visible
):
    with app.app_context():
        insumo_id = _configurar_receta(session, platillo_visible.id, pedido_pedidos.sede_id, "1", "2")
        pago_id = _pago_pendiente(session, pedido_pedidos.id, "mp_stock_tardio")

        resultado = pago_service._aplicar_estado_pago_verificado(
            "mp_stock_tardio", {"encontrado": True, "exitoso": True}
        )

        assert resultado["estado"] == "CONFIRMADO"
        assert session.get(Pago, pago_id).estado == "CONFIRMADO"
        assert MovimientoInventario.query.filter_by(insumo_id=insumo_id, tipo="SALIDA_VENTA").count() == 0
        incidente = IncidenteInventario.query.filter_by(pago_id=pago_id).one()
        assert incidente.estado == "PENDIENTE"


def test_no_se_crea_intento_si_el_stock_ya_no_alcanza(
    client, session, pedido_pedidos, platillo_visible, monkeypatch
):
    with client.application.app_context():
        _configurar_receta(session, platillo_visible.id, pedido_pedidos.sede_id, "0", "1")

    def no_debe_cobrar(**_datos):
        raise AssertionError("No debía contactar a la pasarela sin stock.")

    monkeypatch.setattr(client.application.extensions["pasarela_pago"], "crear_pago", no_debe_cobrar)
    respuesta = client.post(
        f"/api/pedidos/{pedido_pedidos.id}/pagos",
        headers={"X-Seguimiento-Token": pedido_pedidos.token_seguimiento},
        json={"metodo": "TARJETA", "monto": "38.50", "token_pago": {"token": "tok", "payment_method_id": "visa", "installments": 1}},
    )

    assert respuesta.status_code == 409
    assert "stock" in respuesta.get_json()["error"].lower()

def test_incidente_post_pago_avisa_solo_al_administrador_de_su_sede(
    app, session, pedido_pedidos, platillo_visible, token_recepcionista
):
    with app.app_context():
        _configurar_receta(session, platillo_visible.id, pedido_pedidos.sede_id, "0", "1")
        _pago_pendiente(session, pedido_pedidos.id, "mp_alerta_stock")
        token = token_recepcionista["Authorization"].split(" ", 1)[1]
        cliente_socket = socketio.test_client(app, auth={"token": token})
        assert cliente_socket.emit("unirse_alertas_inventario", {"sede_id": pedido_pedidos.sede_id}, callback=True) == {"ok": True}
        cliente_socket.get_received()

        pago_service._aplicar_estado_pago_verificado(
            "mp_alerta_stock", {"encontrado": True, "exitoso": True}
        )

        alertas = [evento for evento in cliente_socket.get_received() if evento["name"] == "alerta_inventario"]
        assert len(alertas) == 1
        assert alertas[0]["args"][0]["pedido_id"] == pedido_pedidos.id
