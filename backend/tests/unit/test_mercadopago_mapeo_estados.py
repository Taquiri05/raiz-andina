# =============================================================================
# backend/tests/unit/test_mercadopago_mapeo_estados.py
# Mapeo de la respuesta de Mercado Pago al estado interno del pago (RF-PAG-01/02)
# Raíz Andina — IS-489 UNSCH 2026
# =============================================================================
"""
Garantía de que el mapeo `status` de Mercado Pago -> `pagos.estado` es
correcto sin depender de cómo se porte el sandbox de Mercado Pago ese día
(la tarjeta de prueba FUND a veces responde `in_process/pending_contingency`
en vez de `rejected`; ver e2e/paso11-pago-mercadopago.spec.js).

A diferencia de test_pago_service.py (que mockea `mercadopago.crear_pago`
entero), acá se mockea solo la capa HTTP (`requests.post`/`requests.get`), de
modo que corre el código real de `_normalizar_pago` + `crear_intento_pago` /
`procesar_webhook_mercadopago`. Nunca hay red real.

Reglas que se verifican:
- `rejected`/`cancelled`  -> FALLIDO con `codigo_error` (= status_detail).
- `in_process`/`pending`/`authorized` -> PENDIENTE, NUNCA FALLIDO: el pago
  puede resolverse después vía webhook.
- `approved` al crear el pago -> sigue PENDIENTE (arch. §8.1/§8.2: solo la
  notificación verificada, el webhook, lo pasa a CONFIRMADO).
"""
import json

import pytest

from app import sockets
from app.extensions import db
from app.integrations import mercadopago
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.services import pago_service


class _RespuestaFalsa:
    """Mínimo de `requests.Response` que usa `mercadopago._normalizar_pago`."""

    def __init__(self, cuerpo: dict, status_code: int = 201):
        self.status_code = status_code
        self._cuerpo = cuerpo
        self.content = json.dumps(cuerpo).encode()

    def json(self):
        return self._cuerpo


def _pago_mp(status, status_detail, payment_id=987654321):
    return {"id": payment_id, "status": status, "status_detail": status_detail}


@pytest.fixture
def mp_http(app, monkeypatch):
    """Configura llaves falsas y deja a cada test fijar la respuesta HTTP de Mercado Pago."""
    app.config["MP_ACCESS_TOKEN"] = "TEST-token-falso"
    estado = {"respuesta": None}

    def _post(url, **kwargs):
        estado["solicitud"] = kwargs
        return estado["respuesta"]

    def _get(url, **kwargs):
        pago = estado["respuesta"]
        datos = estado["solicitud"]["json"]
        return _RespuestaFalsa({
            "external_reference": datos["external_reference"],
            "transaction_amount": datos["transaction_amount"],
            "currency_id": "PEN", "metadata": datos.get("metadata"),
            **pago.json(),
        }, pago.status_code)

    monkeypatch.setattr(mercadopago.requests, "post", _post)
    monkeypatch.setattr(mercadopago.requests, "get", _get)
    return estado


def _crear_intento(pedido):
    return pago_service.crear_intento_pago(
        pedido.id, {"metodo": "TARJETA", "monto": 38.50,
                    "token_pago": {"token": "tkn", "payment_method_id": "visa", "installments": 1}},
        token_seguimiento=pedido.token_seguimiento,
    )


@pytest.mark.parametrize(("metodo", "dato"), [
    ("PAGOEFECTIVO", None),
    ("TARJETA", {"token": "simulado", "payment_method_id": " PAGOEFECTIVO_ATM "}),
    ("YAPE", {"token": "simulado", "payment_method_id": " PAGOEFECTIVO_ATM "}),
])
def test_adaptador_no_envia_creacion_de_cip(app, mp_http, metodo, dato):
    with app.app_context(), pytest.raises(mercadopago.MercadoPagoError):
        mercadopago.crear_pago(
            monto=38.50, metodo=metodo, token_o_dato=dato, descripcion="Pedido de prueba",
            referencia_externa="RAIZ-PRUEBA", email="qa@example.test", intento_id=1,
        )
    assert "solicitud" not in mp_http


@pytest.mark.parametrize(("metodo", "id_enviado", "id_esperado"), [
    ("TARJETA", "visa", "visa"),
    ("YAPE", "yape", "yape"),
    ("YAPE", None, "yape"),
    ("YAPE", "visa", "yape"),
])
def test_adaptador_conserva_tarjeta_y_yape(app, mp_http, metodo, id_enviado, id_esperado):
    mp_http["respuesta"] = _RespuestaFalsa(_pago_mp("pending", "pending_contingency"))
    with app.app_context():
        resultado = mercadopago.crear_pago(
            monto=38.50, metodo=metodo,
            token_o_dato={"token": "simulado", "payment_method_id": id_enviado, "installments": 1},
            descripcion="Pedido de prueba", referencia_externa="RAIZ-PRUEBA",
            email="qa@example.test", intento_id=1,
        )
    assert resultado["id"] == 987654321
    assert mp_http["solicitud"]["json"]["payment_method_id"] == id_esperado
    assert mp_http["solicitud"]["json"]["token"] == "simulado"
    assert mp_http["solicitud"]["headers"]["X-Idempotency-Key"]


@pytest.mark.parametrize("tipo_brick", ["DNI", "CE", "C.E", "RUC", "Otro"])
def test_tarjeta_reenvia_identificacion_sin_reescribir_el_brick(app, mp_http, tipo_brick):
    mp_http["respuesta"] = _RespuestaFalsa(_pago_mp("pending", "pending_contingency"))
    with app.app_context():
        mercadopago.crear_pago(
            monto=38.50, metodo="TARJETA",
            token_o_dato={"token": "simulado", "payment_method_id": "visa", "installments": 1,
                          "issuer_id": "310", "payer": {"identification": {"type": tipo_brick, "number": "12345678"}}},
            descripcion="Pedido de prueba", referencia_externa="RAIZ-PRUEBA",
            email="qa@example.test",
        )
    datos = mp_http["solicitud"]["json"]
    assert datos["payer"]["identification"] == {"type": tipo_brick, "number": "12345678"}
    assert datos["issuer_id"] == "310"


def test_busqueda_retorna_none_solo_si_la_respuesta_valida_no_tiene_resultados(app, mp_http, monkeypatch):
    with app.app_context():
        monkeypatch.setattr(mercadopago.requests, "get", lambda *_a, **_kw: _RespuestaFalsa({"results": []}, 200))
        assert mercadopago.buscar_intento("RAIZ-PRUEBA", 4) is None
        monkeypatch.setattr(mercadopago.requests, "get", lambda *_a, **_kw: _RespuestaFalsa({}, 200))
        with pytest.raises(mercadopago.MercadoPagoError):
            mercadopago.buscar_intento("RAIZ-PRUEBA", 4)


class TestNormalizarPago:
    """`_normalizar_pago`: status de Mercado Pago -> `exitoso` True / False / None."""

    def test_approved_es_exitoso(self):
        r = mercadopago._normalizar_pago(_RespuestaFalsa(_pago_mp("approved", "accredited")))
        assert r["exitoso"] is True
        assert r["codigo_error"] is None

    @pytest.mark.parametrize(
        "status,detalle",
        [
            ("rejected", "cc_rejected_insufficient_amount"),
            ("rejected", "cc_rejected_other_reason"),
            ("cancelled", "expired"),
        ],
    )
    def test_rejected_y_cancelled_son_fallo_con_codigo(self, status, detalle):
        r = mercadopago._normalizar_pago(_RespuestaFalsa(_pago_mp(status, detalle)))
        assert r["exitoso"] is False
        assert r["codigo_error"] == detalle

    @pytest.mark.parametrize(
        "status,detalle",
        [
            ("in_process", "pending_contingency"),
            ("in_process", "pending_review_manual"),
            ("pending", "pending_waiting_payment"),
            ("authorized", "pending_capture"),
        ],
    )
    def test_estados_intermedios_no_son_ni_exito_ni_fallo(self, status, detalle):
        r = mercadopago._normalizar_pago(_RespuestaFalsa(_pago_mp(status, detalle)))
        assert r["exitoso"] is None
        assert r["codigo_error"] is None

    def test_error_http_de_mercadopago_es_fallo(self):
        r = mercadopago._normalizar_pago(
            _RespuestaFalsa({"message": "invalid_token", "status": 400}, status_code=400)
        )
        assert r["exitoso"] is False
        assert r["codigo_error"] == "invalid_token"


class TestCrearIntentoPagoMapeo:
    """`crear_intento_pago` con la capa HTTP mockeada: estado final de `pagos`."""

    def test_rejected_queda_fallido_con_codigo_de_error(self, app, pedido_pedidos, mp_http):
        mp_http["respuesta"] = _RespuestaFalsa(_pago_mp("rejected", "cc_rejected_insufficient_amount", 111))
        with app.app_context():
            resultado = _crear_intento(pedido_pedidos)
            assert resultado["estado"] == "FALLIDO"
            assert resultado["codigo_error"] == "cc_rejected_insufficient_amount"
            assert Pago.query.one().mp_payment_id == "111"

    @pytest.mark.parametrize(
        "status,detalle",
        [
            ("in_process", "pending_contingency"),
            ("pending", "pending_waiting_payment"),
        ],
    )
    def test_in_process_y_pending_quedan_pendientes_nunca_fallidos(
        self, app, pedido_pedidos, mp_http, status, detalle
    ):
        mp_http["respuesta"] = _RespuestaFalsa(_pago_mp(status, detalle, 222))
        with app.app_context():
            resultado = _crear_intento(pedido_pedidos)
            assert resultado["estado"] == "PENDIENTE"
            assert resultado["estado"] != "FALLIDO"
            assert resultado["codigo_error"] is None
            # Se guarda el id para poder reconciliarlo luego por webhook.
            assert Pago.query.one().mp_payment_id == "222"

    def test_approved_al_crear_sigue_pendiente_hasta_el_webhook(self, app, pedido_pedidos, mp_http):
        mp_http["respuesta"] = _RespuestaFalsa(_pago_mp("approved", "accredited", 333))
        with app.app_context():
            resultado = _crear_intento(pedido_pedidos)
            assert resultado["estado"] == "PENDIENTE"
            assert db_pedido(pedido_pedidos).estado_pago == "PENDIENTE"


def db_pedido(pedido):
    return db.session.get(Pedido, pedido.id)


class TestWebhookResuelveElEstado:
    """Tras crear el pago, la notificación verificada es la que lo resuelve."""

    def _webhook(self, monkeypatch, payment_id):
        monkeypatch.setattr(pago_service.obtener_pasarela_pago(), "verificar_webhook", lambda **kw: True)
        monkeypatch.setattr(sockets.socketio, "emit", lambda *a, **k: None)
        payload = {"id": f"evt_{payment_id}", "type": "payment", "data": {"id": str(payment_id)}}
        return pago_service.procesar_webhook_mercadopago(payload, {"x-signature": "ts=1,v1=x"})

    def test_in_process_y_luego_approved_termina_confirmado(
        self, app, pedido_pedidos, mp_http, monkeypatch
    ):
        with app.app_context():
            mp_http["respuesta"] = _RespuestaFalsa(_pago_mp("in_process", "pending_contingency", 444))
            assert _crear_intento(pedido_pedidos)["estado"] == "PENDIENTE"

            mp_http["respuesta"] = _RespuestaFalsa(_pago_mp("approved", "accredited", 444), 200)
            assert self._webhook(monkeypatch, 444)["estado"] == "CONFIRMADO"

            assert Pago.query.one().estado == "CONFIRMADO"
            pedido = db_pedido(pedido_pedidos)
            assert pedido.estado_pago == "CONFIRMADO"
            assert pedido.pagado_at is not None

    def test_webhook_que_sigue_in_process_no_cambia_nada(
        self, app, pedido_pedidos, mp_http, monkeypatch
    ):
        with app.app_context():
            mp_http["respuesta"] = _RespuestaFalsa(_pago_mp("in_process", "pending_contingency", 555))
            _crear_intento(pedido_pedidos)

            assert self._webhook(monkeypatch, 555)["estado"] == "PENDIENTE"
            assert Pago.query.one().estado == "PENDIENTE"
            assert db_pedido(pedido_pedidos).estado_pago == "PENDIENTE"

    def test_in_process_y_luego_rejected_termina_fallido_sin_confirmar_el_pedido(
        self, app, pedido_pedidos, mp_http, monkeypatch
    ):
        with app.app_context():
            mp_http["respuesta"] = _RespuestaFalsa(_pago_mp("in_process", "pending_contingency", 666))
            _crear_intento(pedido_pedidos)

            mp_http["respuesta"] = _RespuestaFalsa(
                _pago_mp("rejected", "cc_rejected_insufficient_amount", 666), 200
            )
            assert self._webhook(monkeypatch, 666)["estado"] == "FALLIDO"

            pago = Pago.query.one()
            assert pago.estado == "FALLIDO"
            assert pago.codigo_error == "cc_rejected_insufficient_amount"
            assert db_pedido(pedido_pedidos).estado_pago == "PENDIENTE"
