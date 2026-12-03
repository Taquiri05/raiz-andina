"""Webhook de Mercado Pago (ESC-11, RNF-10): firma real, avisos inválidos, reintentos e idempotencia.

La firma se calcula con HMAC de verdad y un secreto ficticio; la API del proveedor se simula, sin red.
"""
import hashlib
import hmac

import pytest

from app import sockets
from app.core.events import subscribe
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.models.webhook_evento import WebhookEvento
from app.modules.pagos.infrastructure import mercadopago_gateway as mercadopago

SECRETO = "secreto-ficticio-solo-pruebas"
URL = "/api/webhooks/mercadopago"
ID_PAGO = "123456789"


class _Respuesta:
    def __init__(self, status_code, cuerpo=None):
        self.status_code = status_code
        self._cuerpo = cuerpo or {}
        self.content = b"{}"

    def json(self):
        return self._cuerpo


@pytest.fixture
def proveedor(app, monkeypatch, pedido_pedidos):
    """GET /v1/payments simulado: devuelve en orden las respuestas encoladas y repite la última."""
    app.config.update(MP_WEBHOOK_SECRET=SECRETO, MP_ACCESS_TOKEN="TEST-token-ficticio")
    estado = {"respuestas": [_aprobado()], "consultas": 0}

    def _get(url, **kwargs):
        estado["consultas"] += 1
        colas = estado["respuestas"]
        respuesta = colas.pop(0) if len(colas) > 1 else colas[0]
        if isinstance(respuesta, Exception):
            raise respuesta
        if respuesta.status_code == 200:
            return _Respuesta(200, {
                "external_reference": pedido_pedidos.codigo,
                "transaction_amount": 38.50,
                "currency_id": "PEN",
                **respuesta.json(),
            })
        return respuesta

    monkeypatch.setattr(mercadopago.requests, "get", _get)
    monkeypatch.setattr(sockets.socketio, "emit", lambda *a, **k: None)
    return estado


@pytest.fixture
def pago(session, pedido_pedidos):
    registro = Pago(pedido_id=pedido_pedidos.id, metodo="TARJETA", monto=38.50, estado="PENDIENTE",
                    mp_payment_id=ID_PAGO)
    session.add(registro)
    session.commit()
    return registro.id


@pytest.fixture
def confirmaciones():
    recibidas = []
    retirar = subscribe("pago_confirmado", lambda datos: recibidas.append(datos["pedido_id"]))
    yield recibidas
    retirar()


def _aprobado():
    return _Respuesta(200, {"id": int(ID_PAGO), "status": "approved"})


def _estado(status):
    return _Respuesta(200, {"id": int(ID_PAGO), "status": status})


def _firma(data_id=ID_PAGO, solicitud="req-1", secreto=SECRETO):
    parte = f"request-id:{solicitud};" if solicitud else ""
    firma = hmac.new(secreto.encode(), f"id:{data_id};{parte}ts:1704908010;".encode(), hashlib.sha256).hexdigest()
    cabeceras = {"x-signature": f"ts=1704908010,v1={firma}"}
    if solicitud:
        cabeceras["x-request-id"] = solicitud
    return cabeceras


def _avisar(client, *, evento="evt_1", data_id=ID_PAGO, consulta=ID_PAGO, cabeceras=None):
    url = f"{URL}?data.id={consulta}&type=payment" if consulta else URL
    cuerpo = {"id": evento, "type": "payment"}
    if data_id:
        cuerpo["data"] = {"id": data_id}
    return client.post(url, json=cuerpo, headers=_firma() if cabeceras is None else cabeceras)


def _evento(session, evento="evt_1"):
    session.expire_all()
    return WebhookEvento.query.filter_by(evento_id=evento).first()


def _estado_pago(session, pago_id):
    session.expire_all()
    return session.get(Pago, pago_id).estado


class TestAutenticidad:
    @pytest.mark.parametrize("cabeceras", [
        {},
        {"x-signature": "ts=1704908010,v1=falsa", "x-request-id": "req-1"},
        {"x-signature": "ts=1704908010,v1=ñandú", "x-request-id": "req-1"},
        {"x-signature": "sin-formato", "x-request-id": "req-1"},
        _firma(secreto="otro-secreto"),
        _firma(data_id="999"),
        {**_firma(), "x-request-id": "otra-solicitud"},
    ])
    def test_firma_invalida_da_401_sin_consultar_ni_persistir(self, client, session, pago, proveedor, cabeceras):
        assert _avisar(client, cabeceras=cabeceras).status_code == 401
        assert proveedor["consultas"] == 0 and _evento(session) is None
        assert _estado_pago(session, pago) == "PENDIENTE"

    def test_aviso_falso_no_impide_procesar_despues_el_legitimo(self, client, session, pago, proveedor, confirmaciones):
        assert _avisar(client, cabeceras=_firma(secreto="atacante")).status_code == 401
        respuesta = _avisar(client)
        assert respuesta.status_code == 200 and respuesta.get_json()["estado"] == "CONFIRMADO"
        assert len(confirmaciones) == 1 and _evento(session).procesado is True

    def test_aviso_valido_con_monto_distinto_no_confirma(self, client, session, pago, proveedor):
        proveedor["respuestas"] = [
            _Respuesta(200, {"id": int(ID_PAGO), "status": "approved", "transaction_amount": 1}),
        ]
        respuesta = _avisar(client)
        assert respuesta.status_code == 200
        assert "pago_id" not in respuesta.get_json()
        assert _estado_pago(session, pago) == "PENDIENTE"
        assert _evento(session).procesado is False

    def test_data_id_de_la_url_y_del_cuerpo_distintos_se_rechaza(self, client, session, pago, proveedor):
        assert _avisar(client, data_id="999").status_code == 401
        assert proveedor["consultas"] == 0 and _evento(session) is None

    def test_la_firma_cubre_el_data_id_de_la_url_aunque_el_cuerpo_no_lo_traiga(self, client, session, pago, proveedor):
        assert _avisar(client, data_id=None).status_code == 200
        assert _estado_pago(session, pago) == "CONFIRMADO"
        assert _evento(session).payload["data"]["id"] == ID_PAGO

    def test_sin_parametro_en_la_url_usa_el_del_cuerpo(self, client, session, pago, proveedor):
        assert _avisar(client, consulta=None).status_code == 200
        assert _estado_pago(session, pago) == "CONFIRMADO"

    def test_sin_request_id_se_omite_del_manifiesto(self, client, session, pago, proveedor):
        assert _avisar(client, cabeceras=_firma(solicitud=None)).status_code == 200
        assert _estado_pago(session, pago) == "CONFIRMADO"

    def test_sin_secreto_configurado_falla_cerrado(self, app, client, session, pago, proveedor):
        app.config["MP_WEBHOOK_SECRET"] = None
        assert _avisar(client).status_code == 401
        assert _evento(session) is None

    @pytest.mark.parametrize("cuerpo", [[1, 2], "texto", {"type": "payment"}, {"id": "x" * 81}])
    def test_cuerpo_mal_formado_da_400(self, client, proveedor, cuerpo):
        assert client.post(URL, json=cuerpo, headers=_firma()).status_code == 400
        assert proveedor["consultas"] == 0

    def test_data_que_no_es_un_objeto_no_rompe_el_endpoint(self, client, proveedor):
        respuesta = client.post(URL, json={"id": "evt_raro", "data": "texto"}, headers=_firma())
        assert respuesta.status_code == 401


class TestReintentos:
    @pytest.mark.parametrize("fallo", [
        _Respuesta(401, {"message": "invalid_token"}),
        _Respuesta(429, {"message": "too_many_requests"}),
        _Respuesta(500, {"message": "internal_error"}),
        mercadopago.requests.Timeout("sin respuesta"),
    ])
    def test_proveedor_con_error_da_503_no_marca_fallido_y_el_reintento_confirma(
        self, client, session, pago, proveedor, confirmaciones, fallo
    ):
        proveedor["respuestas"] = [fallo, _aprobado()]
        assert _avisar(client).status_code == 503
        assert _estado_pago(session, pago) == "PENDIENTE"
        assert _evento(session).procesado is False and _evento(session).error

        assert _avisar(client).status_code == 200
        assert _estado_pago(session, pago) == "CONFIRMADO" and len(confirmaciones) == 1
        assert _evento(session).procesado is True and _evento(session).error is None

    def test_pago_aun_no_visible_da_401_y_el_reintento_confirma(self, client, session, pago, proveedor):
        proveedor["respuestas"] = [_Respuesta(404), _aprobado()]
        assert _avisar(client).status_code == 401
        assert _avisar(client).status_code == 200
        assert _estado_pago(session, pago) == "CONFIRMADO"

    def test_fallo_al_confirmar_deja_el_evento_sin_procesar_y_admite_reintento(
        self, app, client, session, pago, proveedor, monkeypatch
    ):
        from app.modules.pagos.application.confirmation import ConfirmarPagoVerificado

        original = ConfirmarPagoVerificado.ejecutar

        def _falla(*_args):
            raise RuntimeError("base no disponible")

        monkeypatch.setattr(ConfirmarPagoVerificado, "ejecutar", _falla)
        app.config["PROPAGATE_EXCEPTIONS"] = False
        assert _avisar(client).status_code == 500
        assert _evento(session).procesado is False

        monkeypatch.setattr(ConfirmarPagoVerificado, "ejecutar", original)
        assert _avisar(client).status_code == 200
        assert _estado_pago(session, pago) == "CONFIRMADO"

    def test_resultado_pendiente_no_cierra_el_evento(self, client, session, pago, proveedor):
        proveedor["respuestas"] = [_estado("in_process"), _aprobado()]
        assert _avisar(client).get_json()["estado"] == "PENDIENTE"
        assert _evento(session).procesado is False
        assert _avisar(client).get_json()["estado"] == "CONFIRMADO"

    def test_pago_desconocido_se_reprocesa_cuando_ya_existe(self, client, session, pedido_pedidos, proveedor):
        assert "pago_id" not in _avisar(client).get_json()
        assert _evento(session).procesado is False
        session.add(Pago(pedido_id=pedido_pedidos.id, metodo="TARJETA", monto=38.50, estado="PENDIENTE",
                         mp_payment_id=ID_PAGO))
        session.commit()
        assert _avisar(client).get_json()["estado"] == "CONFIRMADO"


class TestIdempotencia:
    def test_evento_repetido_no_consulta_ni_repite_efectos(self, client, session, pago, proveedor, confirmaciones):
        assert _avisar(client).status_code == 200
        assert _avisar(client).get_json()["duplicado"] is True
        assert proveedor["consultas"] == 1 and len(confirmaciones) == 1
        assert WebhookEvento.query.count() == 1

    def test_dos_eventos_del_mismo_pago_confirman_una_sola_vez(self, client, session, pago, proveedor, confirmaciones):
        assert _avisar(client, evento="evt_a").status_code == 200
        assert _avisar(client, evento="evt_b").status_code == 200
        assert len(confirmaciones) == 1

    def test_id_de_evento_ocupado_por_otro_pago_no_bloquea_al_legitimo(
        self, client, session, pago, proveedor, confirmaciones
    ):
        """El id del evento no va firmado: reutilizar una firma ajena no descarta el aviso de otro pago."""
        session.add(WebhookEvento(evento_id="evt_1", tipo="payment", payload={"data": {"id": "otro"}}, procesado=True))
        session.commit()
        respuesta = _avisar(client)
        assert respuesta.get_json()["estado"] == "CONFIRMADO" and len(confirmaciones) == 1
        assert _evento(session).payload["data"]["id"] == "otro"

    def test_aviso_posterior_con_error_del_proveedor_no_degrada_el_pago(self, client, session, pago, proveedor):
        proveedor["respuestas"] = [_aprobado(), _Respuesta(500)]
        assert _avisar(client, evento="evt_a").status_code == 200
        assert _avisar(client, evento="evt_b").status_code == 503
        assert _estado_pago(session, pago) == "CONFIRMADO"
        assert session.get(Pedido, session.get(Pago, pago).pedido_id).estado_pago == "CONFIRMADO"


class TestConciliacionAnteErrorDelProveedor:
    def test_un_500_al_conciliar_deja_el_pago_pendiente(self, app, session, pago, proveedor):
        from datetime import timedelta

        from app.services import pago_service

        registro = session.get(Pago, pago)
        registro.created_at = registro.created_at - timedelta(minutes=10)
        session.commit()
        proveedor["respuestas"] = [_Respuesta(500)]
        resultado = pago_service.conciliar_pagos_pendientes()
        assert resultado["errores"] == 1 and resultado["rechazados"] == 0
        assert _estado_pago(session, pago) == "PENDIENTE"
