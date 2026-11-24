"""Pruebas del bus síncrono de eventos de dominio (ESC-17)."""
from datetime import datetime

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.core.events import subscribe
from app.extensions import db
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.services import pago_service, takeaway_service


def _datos_pedido(platillo_id: int, sede_id: int) -> dict:
    return {
        "sede_id": sede_id,
        "modalidad": "RECOJO",
        "items": [{"producto_id": platillo_id, "cantidad": 1}],
        "invitado_nombre": "Evento Prueba",
        "invitado_telefono": "987654321",
        "invitado_email": "evento@prueba.com",
    }


def test_suscriptor_nuevo_recibe_pedido_creado_sin_tocar_el_servicio_publicador(
    app, platillo_visible, sede_demo
):
    recibidos = []
    desuscribir = subscribe("pedido_creado", recibidos.append)
    try:
        with app.app_context():
            pedido = takeaway_service.crear_pedido(
                _datos_pedido(platillo_visible.id, sede_demo.id)
            )
        assert recibidos == [
            {
                "pedido_id": pedido["id"],
                "codigo": pedido["codigo"],
                "sede_id": sede_demo.id,
                "estado": "RECIBIDO",
                "estado_pago": "PENDIENTE",
            }
        ]
    finally:
        desuscribir()


def test_suscriptor_que_falla_no_revierte_pedido(app, platillo_visible, sede_demo):
    def fallar(_datos):
        raise RuntimeError("fallo simulado de una reacción secundaria")

    desuscribir = subscribe("pedido_creado", fallar)
    try:
        with app.app_context():
            resultado = takeaway_service.crear_pedido(
                _datos_pedido(platillo_visible.id, sede_demo.id)
            )
            assert db.session.get(Pedido, resultado["id"]) is not None
    finally:
        desuscribir()


def test_suscriptor_que_falla_no_revierte_pago_confirmado(
    app, session, pedido_pedidos
):
    def fallar(_datos):
        raise RuntimeError("fallo simulado de una reacción secundaria")

    desuscribir = subscribe("pago_confirmado", fallar)
    try:
        with app.app_context():
            pago = Pago(
                pedido_id=pedido_pedidos.id,
                metodo="TARJETA",
                monto=38.50,
                estado="PENDIENTE",
                mp_payment_id="mp_evento_fallido",
            )
            session.add(pago)
            session.commit()

            resultado = pago_service._aplicar_estado_pago_verificado(
                "mp_evento_fallido",
                {"encontrado": True, "exitoso": True, "id": "mp_evento_fallido"},
            )

            assert resultado["estado"] == "CONFIRMADO"
            assert db.session.get(Pago, pago.id).estado == "CONFIRMADO"
            assert db.session.get(Pedido, pedido_pedidos.id).estado_pago == "CONFIRMADO"
    finally:
        desuscribir()


def test_evento_no_se_despacha_si_el_commit_del_pedido_falla(
    app, platillo_visible, sede_demo, monkeypatch
):
    recibidos = []
    desuscribir = subscribe("pedido_creado", recibidos.append)
    try:
        with app.app_context():
            def fallar_commit():
                raise SQLAlchemyError("fallo de commit simulado")

            monkeypatch.setattr(db.session, "commit", fallar_commit)
            with pytest.raises(SQLAlchemyError):
                takeaway_service.crear_pedido(
                    _datos_pedido(platillo_visible.id, sede_demo.id)
                )
            db.session.rollback()

        assert recibidos == []
    finally:
        desuscribir()


def test_evento_de_cambio_de_estado_llega_despues_del_commit(
    app, session, pedido_pedidos
):
    recibidos = []
    desuscribir = subscribe("pedido_estado_cambiado", recibidos.append)
    try:
        with app.app_context():
            pedido = db.session.get(Pedido, pedido_pedidos.id)
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            takeaway_service.cambiar_estado_pedido(
                pedido_pedidos.id, "EN_PREPARACION"
            )

            assert recibidos[0]["pedido_id"] == pedido_pedidos.id
            assert recibidos[0]["estado"] == "EN_PREPARACION"
    finally:
        desuscribir()

def test_pago_confirmado_no_se_publica_si_falla_su_commit(
    app, session, pedido_pedidos, monkeypatch
):
    recibidos = []
    desuscribir = subscribe("pago_confirmado", recibidos.append)
    try:
        with app.app_context():
            pago = Pago(
                pedido_id=pedido_pedidos.id,
                metodo="TARJETA",
                monto=38.50,
                estado="PENDIENTE",
                mp_payment_id="mp_commit_fallido",
            )
            session.add(pago)
            session.commit()

            def fallar_commit():
                raise SQLAlchemyError("fallo de commit simulado")

            monkeypatch.setattr(db.session, "commit", fallar_commit)
            with pytest.raises(SQLAlchemyError):
                pago_service._aplicar_estado_pago_verificado(
                    "mp_commit_fallido", {"encontrado": True, "exitoso": True}
                )
            db.session.rollback()

        assert recibidos == []
    finally:
        desuscribir()
