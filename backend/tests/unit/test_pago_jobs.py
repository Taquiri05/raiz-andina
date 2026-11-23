"""ESC-08/ESC-13: conciliación de pagos pendientes de Mercado Pago."""
from datetime import datetime, timedelta

from app.core.events import subscribe
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.services import pago_service
from app.core.domain.tiempo import ahora_columna


def _crear_pago_pendiente(session, pedido_id, payment_id, *, antiguedad_min=6, intentos=0):
    pago = Pago(
        pedido_id=pedido_id,
        metodo="TARJETA",
        monto=38.50,
        estado="PENDIENTE",
        mp_payment_id=payment_id,
        intentos_conciliacion=intentos,
        created_at=ahora_columna() - timedelta(minutes=antiguedad_min),
    )
    session.add(pago)
    session.commit()
    return pago.id


def _capturar_confirmaciones():
    emitidos = []
    desuscribir = subscribe(
        "pago_confirmado",
        lambda datos: emitidos.append(("pago_confirmado", datos["pedido_id"])),
    )
    return emitidos, desuscribir


def test_pago_aprobado_sin_webhook_se_confirma_en_conciliacion(
    app, session, pedido_pedidos, monkeypatch
):
    with app.app_context():
        pago_id = _crear_pago_pendiente(session, pedido_pedidos.id, "mp_conciliado")
        emitidos, desuscribir = _capturar_confirmaciones()
        monkeypatch.setattr(
            app.extensions["pasarela_pago"],
            "consultar_pago",
            lambda payment_id: {"encontrado": True, "exitoso": True, "id": payment_id},
        )

        resultado = pago_service.conciliar_pagos_pendientes()

        assert resultado["confirmados"] == 1
        assert Pago.query.get(pago_id).estado == "CONFIRMADO"
        assert Pedido.query.get(pedido_pedidos.id).estado_pago == "CONFIRMADO"
        assert Pago.query.get(pago_id).intentos_conciliacion == 1
        assert emitidos == [("pago_confirmado", pedido_pedidos.id)]
        desuscribir()


def test_webhook_y_conciliador_no_confirman_dos_veces(
    app, session, pedido_pedidos, monkeypatch
):
    with app.app_context():
        pago_id = _crear_pago_pendiente(session, pedido_pedidos.id, "mp_race")
        emitidos, desuscribir = _capturar_confirmaciones()
        monkeypatch.setattr(app.extensions["pasarela_pago"], "verificar_webhook", lambda **kw: True)
        monkeypatch.setattr(
            app.extensions["pasarela_pago"],
            "consultar_pago",
            lambda payment_id: {"encontrado": True, "exitoso": True, "id": payment_id},
        )

        # Simula el punto de carrera real: el conciliador ya reclamó el pago y
        # recibió ``approved`` de Mercado Pago cuando entra el webhook.
        payment_id_reclamado = pago_service._reclamar_pago_para_conciliacion(
            pago_id, ahora_columna() - timedelta(minutes=5)
        )
        assert payment_id_reclamado == "mp_race"
        pago_service.procesar_webhook_mercadopago(
            {"id": "evt_race", "type": "payment", "data": {"id": "mp_race"}},
            {"x-signature": "ts=1,v1=x", "x-request-id": "req-race"},
        )
        # Al reanudar, el conciliador usa la misma transición bloqueada y ve
        # el estado ya confirmado: éxito idempotente sin segundo aviso.
        resultado = pago_service._aplicar_estado_pago_verificado(
            payment_id_reclamado,
            {"encontrado": True, "exitoso": True, "id": payment_id_reclamado},
        )

        assert resultado["idempotente"] is True
        assert Pago.query.get(pago_id).estado == "CONFIRMADO"
        assert emitidos == [("pago_confirmado", pedido_pedidos.id)]
        desuscribir()


def test_pago_rechazado_o_inexistente_no_rompe_conciliacion(
    app, session, pedido_pedidos, monkeypatch
):
    with app.app_context():
        rechazado_id = _crear_pago_pendiente(session, pedido_pedidos.id, "mp_rechazado")
        inexistente_id = _crear_pago_pendiente(session, pedido_pedidos.id, "mp_inexistente")

        def consultar(payment_id):
            if payment_id == "mp_rechazado":
                return {
                    "encontrado": True,
                    "exitoso": False,
                    "id": payment_id,
                    "codigo_error": "cc_rejected",
                }
            return {"encontrado": False, "exitoso": None, "id": None}

        monkeypatch.setattr(app.extensions["pasarela_pago"], "consultar_pago", consultar)
        resultado = pago_service.conciliar_pagos_pendientes()

        assert resultado["rechazados"] == 1
        assert resultado["errores"] == 1
        assert Pago.query.get(rechazado_id).estado == "FALLIDO"
        pago_inexistente = Pago.query.get(inexistente_id)
        assert pago_inexistente.estado == "PENDIENTE"
        assert pago_inexistente.codigo_error == "pago_no_encontrado_pasarela"


def test_conciliacion_respeta_maximo_de_intentos(
    app, session, pedido_pedidos, monkeypatch
):
    with app.app_context():
        app.config["PAGOS_CONCILIACION_MAX_INTENTOS"] = 2
        pago_id = _crear_pago_pendiente(
            session, pedido_pedidos.id, "mp_sin_reintentos", intentos=2
        )
        monkeypatch.setattr(
            app.extensions["pasarela_pago"],
            "consultar_pago",
            lambda _payment_id: (_ for _ in ()).throw(AssertionError("no debía consultar")),
        )

        resultado = pago_service.conciliar_pagos_pendientes()

        assert resultado["evaluados"] == 0
        assert Pago.query.get(pago_id).intentos_conciliacion == 2
