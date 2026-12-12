# =============================================================================
# backend/tests/integration/test_pago_routes.py
# Pruebas de integración — POST /api/pedidos/:id/pagos y
# POST /api/webhooks/mercadopago (RF-PAG-01 a 03). Todas las llamadas a
# Mercado Pago se mockean — nunca red real.
# Raíz Andina — IS-489 UNSCH 2026
# =============================================================================
import pytest

from app import sockets
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.integrations.mercadopago import MercadoPagoError
from app.modules.pagos.infrastructure.gateway import crear_pasarela_configurada
from app.services import pago_service

FIRMA_VALIDA = "ts=1704908010,v1=firma_de_prueba"


class TestCrearPagoEndpoint:
    """POST /api/pedidos/:id/pagos (RF-PAG-01)."""

    @pytest.mark.parametrize(("token", "estado"), [("e2e-pendiente", "PENDIENTE"), ("e2e-rechazado", "FALLIDO")])
    def test_pasarela_de_playwright_no_necesita_credenciales(
        self, app, client, pedido_pedidos, monkeypatch, token, estado
    ):
        pasarela = crear_pasarela_configurada("tests.pasarela_e2e.PasarelaE2E")
        monkeypatch.setitem(app.extensions, "pasarela_pago", pasarela)
        respuesta = client.post(
            f"/api/pedidos/{pedido_pedidos.id}/pagos",
            headers={"X-Seguimiento-Token": pedido_pedidos.token_seguimiento},
            json={"metodo": "TARJETA", "monto": 38.50,
                  "token_pago": {"token": token, "payment_method_id": "visa", "installments": 1}},
        )
        assert respuesta.status_code == 201
        assert respuesta.get_json()["estado"] == estado

    def test_invitado_paga_pedido_de_invitado(self, client, pedido_pedidos, monkeypatch):
        monkeypatch.setattr(
            client.application.extensions["pasarela_pago"],
            "crear_pago",
            lambda **kw: {"id": "mp_1", "exitoso": True, "codigo_error": None},
        )
        respuesta = client.post(
            f"/api/pedidos/{pedido_pedidos.id}/pagos",
            headers={"X-Seguimiento-Token": pedido_pedidos.token_seguimiento},
            json={"metodo": "TARJETA", "monto": 38.50, "token_pago": {"token": "tkn_abc", "payment_method_id": "visa", "installments": 1}},
        )
        assert respuesta.status_code == 201
        assert respuesta.get_json()["estado"] == "PENDIENTE"

    def test_cliente_autenticado_paga_su_pedido(
        self, client, token_cliente, usuario_cliente, pedido_pedidos_cliente, monkeypatch
    ):
        monkeypatch.setattr(
            client.application.extensions["pasarela_pago"],
            "crear_pago",
            lambda **kw: {"id": "mp_2", "exitoso": True, "codigo_error": None},
        )
        respuesta = client.post(
            f"/api/pedidos/{pedido_pedidos_cliente.id}/pagos",
            headers=token_cliente,
            json={"metodo": "YAPE", "monto": 38.50, "token_pago": {"token": "tkn_yape", "payment_method_id": "yape", "installments": 1}},
        )
        assert respuesta.status_code == 201

    @pytest.mark.parametrize("metodo, proveedor", [("TARJETA", "visa"), ("YAPE", "yape")])
    @pytest.mark.parametrize("invitado", [True, False])
    def test_checkout_reanudado_respeta_autorizacion_e_idempotencia(
        self, client, session, pedido_pedidos, pedido_pedidos_cliente, token_cliente,
        monkeypatch, metodo, proveedor, invitado,
    ):
        pedido = pedido_pedidos if invitado else pedido_pedidos_cliente
        url = f"/api/pedidos/{pedido.id}/pagos"
        llamadas = []

        def crear(**datos):
            llamadas.append(datos)
            return {"id": "transicion-simulada", "exitoso": None, "codigo_error": None}

        monkeypatch.setattr(client.application.extensions["pasarela_pago"], "crear_pago", crear)
        datos = {"metodo": metodo, "monto": 38.50,
                 "token_pago": {"token": "simulado", "payment_method_id": proveedor}}
        assert client.post(url, json=datos, headers={"X-Seguimiento-Token": "invalido"}).status_code == (
            404 if invitado else 403
        )
        assert not llamadas
        assert session.query(Pago).filter_by(pedido_id=pedido.id).count() == 0
        headers = {"X-Seguimiento-Token": pedido.token_seguimiento} if invitado else token_cliente
        primero = client.post(url, json=datos, headers=headers)
        repetido = client.post(url, json=datos, headers=headers)
        assert primero.status_code == repetido.status_code == 201
        assert primero.get_json()["id"] == repetido.get_json()["id"]
        assert len(llamadas) == 1 and llamadas[0]["metodo"] == metodo
        assert session.query(Pago).filter_by(pedido_id=pedido.id).count() == 1

    def test_cliente_no_puede_pagar_pedido_ajeno(
        self, client, token_admin, usuario_admin, pedido_pedidos_cliente, monkeypatch
    ):
        """token_admin no es dueño del pedido (que pertenece a usuario_cliente)."""

        def _fallar(**kw):
            raise AssertionError("No debía llamar a Mercado Pago.")

        monkeypatch.setattr(client.application.extensions["pasarela_pago"], "crear_pago", _fallar)
        respuesta = client.post(
            f"/api/pedidos/{pedido_pedidos_cliente.id}/pagos",
            headers=token_admin,
            json={"metodo": "TARJETA", "monto": 38.50, "token_pago": {"token": "tkn_x", "payment_method_id": "visa", "installments": 1}},
        )
        assert respuesta.status_code == 403

    @pytest.mark.parametrize(("metodo", "token_pago"), [
        ("TARJETA", {"token": "opaco/de-prueba", "payment_method_id": "visa", "issuer_id": "",
                     "payer": {"identification": {"type": "Otro", "number": "documento"}}}),
        ("YAPE", {"token": "opaco/de-prueba"}),
    ])
    def test_acepta_datos_del_sdk_sin_exigir_campos_opcionales(
        self, client, pedido_pedidos, monkeypatch, metodo, token_pago
    ):
        recibido = {}

        def crear(**datos):
            recibido.update(datos)
            return {"id": "mp-sdk", "exitoso": None, "codigo_error": None}

        monkeypatch.setattr(client.application.extensions["pasarela_pago"], "crear_pago", crear)
        respuesta = client.post(
            f"/api/pedidos/{pedido_pedidos.id}/pagos",
            headers={"X-Seguimiento-Token": pedido_pedidos.token_seguimiento},
            json={"metodo": metodo, "monto": 38.50, "token_pago": token_pago},
        )
        assert respuesta.status_code == 201
        assert recibido["token_o_dato"] == token_pago

    def test_monto_cliente_no_altera_total_cobrado(self, client, pedido_pedidos, monkeypatch):
        recibido = {}
        monkeypatch.setattr(
            client.application.extensions["pasarela_pago"],
            "crear_pago",
            lambda **kw: recibido.update(kw) or {
                "id": "mp_total_endpoint",
                "exitoso": None,
                "codigo_error": None,
            },
        )
        respuesta = client.post(
            f"/api/pedidos/{pedido_pedidos.id}/pagos",
            headers={"X-Seguimiento-Token": pedido_pedidos.token_seguimiento},
            json={"metodo": "TARJETA", "monto": 999.99, "token_pago": {"token": "tkn_x", "payment_method_id": "visa", "installments": 1}},
        )
        assert respuesta.status_code == 201
        assert recibido["monto"] == 38.50

    def test_pago_fallido_permite_reintento(self, client, pedido_pedidos, monkeypatch):
        respuestas = iter(
            [
                {"id": "mp_fail", "exitoso": False, "codigo_error": "cc_rejected_other_reason"},
                {"id": "mp_ok", "exitoso": True, "codigo_error": None},
            ]
        )
        monkeypatch.setattr(client.application.extensions["pasarela_pago"], "crear_pago", lambda **kw: next(respuestas))

        primero = client.post(
            f"/api/pedidos/{pedido_pedidos.id}/pagos",
            headers={"X-Seguimiento-Token": pedido_pedidos.token_seguimiento},
            json={"metodo": "TARJETA", "monto": 38.50, "token_pago": {"token": "tkn_1", "payment_method_id": "visa", "installments": 1}},
        )
        assert primero.status_code == 201
        assert primero.get_json()["estado"] == "FALLIDO"

        segundo = client.post(
            f"/api/pedidos/{pedido_pedidos.id}/pagos",
            headers={"X-Seguimiento-Token": pedido_pedidos.token_seguimiento},
            json={"metodo": "TARJETA", "monto": 38.50, "token_pago": {"token": "tkn_2", "payment_method_id": "visa", "installments": 1}},
        )
        assert segundo.status_code == 201
        assert segundo.get_json()["estado"] == "PENDIENTE"

    @pytest.mark.parametrize(("metodo", "token_pago"), [
        ("PAGOEFECTIVO", None),
        ("TARJETA", {"token": "simulado", "payment_method_id": " PagoEfectivo_ATM "}),
        ("YAPE", {"token": "simulado", "payment_method_id": "pagoefectivo_atm", "installments": 1}),
        ("TARJETA", {"token": "simulado", "payment_method_id": "visa\u200b", "installments": 1}),
        ("TARJETA", {"token": "simulado", "payment_method_id": "cuenta", "installments": 1}),
        ("TARJETA", {"token": "simulado", "payment_method_id": ["visa"], "installments": 1}),
    ])
    def test_bloquea_cip_sin_reservar_un_intento(self, client, pedido_pedidos, monkeypatch, metodo, token_pago):
        def prohibido(**_):
            pytest.fail("No debe llamarse al proveedor para generar CIP")

        monkeypatch.setattr(client.application.extensions["pasarela_pago"], "crear_pago", prohibido)
        respuesta = client.post(
            f"/api/pedidos/{pedido_pedidos.id}/pagos",
            headers={"X-Seguimiento-Token": pedido_pedidos.token_seguimiento},
            json={"metodo": metodo, "monto": 38.50, "token_pago": token_pago},
        )
        assert respuesta.status_code == 400
        with client.application.app_context():
            assert Pago.query.filter_by(pedido_id=pedido_pedidos.id).count() == 0

    def test_tarjeta_sin_token_pago_da_400(self, client, pedido_pedidos):
        respuesta = client.post(
            f"/api/pedidos/{pedido_pedidos.id}/pagos",
            headers={"X-Seguimiento-Token": pedido_pedidos.token_seguimiento},
            json={"metodo": "TARJETA", "monto": 38.50},
        )
        assert respuesta.status_code == 400

    def test_pedido_inexistente_404(self, client):
        respuesta = client.post(
            "/api/pedidos/9999/pagos",
            json={"metodo": "TARJETA", "monto": 10.00, "token_pago": {"token": "tkn_x", "payment_method_id": "visa", "installments": 1}},
        )
        assert respuesta.status_code == 404

    def test_metodo_invalido_da_400(self, client, pedido_pedidos):
        respuesta = client.post(
            f"/api/pedidos/{pedido_pedidos.id}/pagos",
            headers={"X-Seguimiento-Token": pedido_pedidos.token_seguimiento},
            json={"metodo": "PLIN", "monto": 38.50, "token_pago": {"token": "tkn_x", "payment_method_id": "visa", "installments": 1}},
        )
        assert respuesta.status_code == 400


@pytest.fixture
def cip_historico(client, session, pedido_pedidos):
    with client.application.app_context():
        pago = Pago(pedido_id=pedido_pedidos.id, metodo="PAGOEFECTIVO", canal="ONLINE",
                    estado="PENDIENTE", monto=38.50, codigo_error="verificando_pasarela")
        session.add(pago)
        session.flush()
        pago_id = pago.id
        session.commit()
        return pago_id


def test_cip_historico_se_recupera_sin_segundo_cobro(client, session, pedido_pedidos, cip_historico, monkeypatch):
    pasarela = client.application.extensions["pasarela_pago"]

    def prohibido(**_):
        pytest.fail("El ticket anterior no debe generar otro cobro")

    monkeypatch.setattr(pasarela, "crear_pago", prohibido)
    url = f"/api/pedidos/{pedido_pedidos.id}/pagos"
    credencial = {"X-Seguimiento-Token": pedido_pedidos.token_seguimiento}
    datos = {"metodo": "YAPE", "monto": "999.00",
             "token_pago": {"token": "otro", "payment_method_id": "yape", "installments": 1}}
    assert client.post(url, json=datos).status_code == 404
    assert client.post(url, json=datos, headers={"X-Seguimiento-Token": "ajeno"}).status_code == 404
    respuesta = client.post(url, json=datos, headers=credencial)
    assert respuesta.status_code == 201
    assert respuesta.get_json()["id"] == cip_historico
    assert respuesta.get_json()["metodo"] == "PAGOEFECTIVO"

    instrucciones = {"url": "https://www.mercadopago.com.pe/payments/instrucciones", "referencia": "test"}
    monkeypatch.setattr(pasarela, "buscar_intento", lambda codigo, intento: {
        "encontrado": True, "id": "mp-recuperado", "exitoso": None, "instrucciones": instrucciones,
        "identidad": {"intento": intento, "pedido": codigo, "monto": "38.50", "moneda": "PEN"},
    })
    assert client.get(url + "/instrucciones").status_code == 404
    buscar_valido = pasarela.buscar_intento

    def otro_monto(codigo, intento):
        resultado = buscar_valido(codigo, intento)
        resultado["identidad"]["monto"] = "0.01"
        resultado["exitoso"] = True
        return resultado

    monkeypatch.setattr(pasarela, "buscar_intento", otro_monto)
    seguimiento = client.get(f"/api/pedidos/estado/{pedido_pedidos.codigo}", headers=credencial)
    assert seguimiento.get_json()["estado_pago"] == "PENDIENTE"
    with client.application.app_context():
        assert session.get(Pago, cip_historico).mp_payment_id is None

    monkeypatch.setattr(pasarela, "buscar_intento", buscar_valido)
    ticket = client.get(url + "/instrucciones", headers=credencial)
    assert ticket.status_code == 200
    assert ticket.headers["Cache-Control"] == "no-store"
    assert ticket.get_json()["instrucciones_pago"] == instrucciones
    with client.application.app_context():
        pago = session.get(Pago, cip_historico)
        assert pago.mp_payment_id == "mp-recuperado"
        assert pago.estado == "PENDIENTE"
        assert pago.pedido.estado_pago == "PENDIENTE"


@pytest.mark.parametrize("hay_fallo", [False, True])
def test_ticket_historico_distingue_busqueda_vacia_de_fallo(
    client, session, pedido_pedidos, cip_historico, monkeypatch, hay_fallo,
):
    pasarela = client.application.extensions["pasarela_pago"]

    def prohibido(**_):
        pytest.fail("No se debe crear un ticket al consultar")

    monkeypatch.setattr(pasarela, "crear_pago", prohibido)
    def buscar(*_):
        if hay_fallo:
            raise MercadoPagoError("Fallo simulado")
        return None

    monkeypatch.setattr(pasarela, "buscar_intento", buscar)
    url = f"/api/pedidos/{pedido_pedidos.id}/pagos"
    headers = {"X-Seguimiento-Token": pedido_pedidos.token_seguimiento}
    ticket = client.get(url + "/instrucciones", headers=headers)
    if hay_fallo:
        assert ticket.status_code == 502
        assert ticket.get_json()["codigo"] == "TICKET_NO_VERIFICABLE"
    else:
        assert ticket.status_code == 200
        assert ticket.headers["Cache-Control"] == "no-store"
        assert ticket.get_json() == {"instrucciones_pago": None}
    with client.application.app_context():
        pago = session.get(Pago, cip_historico)
        assert pago.mp_payment_id is None and pago.estado == pago.pedido.estado_pago == "PENDIENTE"



def test_pedido_expirado_no_llama_pasarela(client, session, pedido_pedidos, monkeypatch):
    from datetime import timedelta
    from app.core.domain.tiempo import ahora_columna

    def prohibido(**kwargs):
        raise AssertionError("No se debe crear un pago online")

    monkeypatch.setattr(client.application.extensions["pasarela_pago"], "crear_pago", prohibido)
    url = f"/api/pedidos/{pedido_pedidos.id}/pagos"
    headers = {"X-Seguimiento-Token": pedido_pedidos.token_seguimiento}
    datos = {"metodo": "TARJETA", "monto": "38.50", "token_pago": {"token": "simulado", "payment_method_id": "visa", "installments": 1}}
    with client.application.app_context():
        pedido = session.get(Pedido, pedido_pedidos.id)
        pedido.created_at = ahora_columna() - timedelta(hours=1)
        session.commit()
    assert client.post(url, json=datos, headers=headers).get_json()["codigo"] == "PEDIDO_NO_PAGABLE"


class TestWebhookMercadoPagoEndpoint:
    """POST /api/webhooks/mercadopago (RF-PAG-02)."""

    def _crear_pago_pendiente(self, session, pedido_id, mp_payment_id="mp_wh_1"):
        from app.models.pago import Pago

        pago = Pago(
            pedido_id=pedido_id, metodo="TARJETA", monto=38.50, estado="PENDIENTE",
            mp_payment_id=mp_payment_id,
        )
        session.add(pago)
        session.commit()
        return pago.id

    def _headers_firma_valida(self, client, monkeypatch):
        monkeypatch.setattr(client.application.extensions["pasarela_pago"], "verificar_webhook", lambda **kw: True)
        return {"x-signature": FIRMA_VALIDA, "x-request-id": "req-1"}

    def test_webhook_sin_jwt_es_publico(self, client):
        """El endpoint no exige Authorization — lo llama Mercado Pago, no un cliente nuestro."""
        respuesta = client.post("/api/webhooks/mercadopago", json={"type": "payment"})
        # Sin JWT no da 401 de autenticación; falla más adelante por falta de id de evento.
        assert respuesta.status_code == 400

    def test_webhook_confirma_pago(self, client, session, pedido_pedidos, monkeypatch):
        with client.application.app_context():
            self._crear_pago_pendiente(session, pedido_pedidos.id)

        headers = self._headers_firma_valida(client, monkeypatch)
        monkeypatch.setattr(
            client.application.extensions["pasarela_pago"],
            "consultar_pago",
            lambda payment_id: {"encontrado": True, "exitoso": True, "id": payment_id, "codigo_error": None},
        )
        monkeypatch.setattr(sockets.socketio, "emit", lambda *a, **k: None)

        respuesta = client.post(
            "/api/webhooks/mercadopago",
            json={"id": "evt_1", "type": "payment", "data": {"id": "mp_wh_1"}},
            headers=headers,
        )
        assert respuesta.status_code == 200
        assert respuesta.get_json()["estado"] == "CONFIRMADO"

        with client.application.app_context():
            from app.models.pedido import Pedido

            assert Pedido.query.get(pedido_pedidos.id).estado_pago == "CONFIRMADO"

    def test_webhook_duplicado_responde_200_sin_reprocesar(
        self, client, session, pedido_pedidos, monkeypatch
    ):
        with client.application.app_context():
            self._crear_pago_pendiente(session, pedido_pedidos.id)

        headers = self._headers_firma_valida(client, monkeypatch)
        monkeypatch.setattr(
            client.application.extensions["pasarela_pago"],
            "consultar_pago",
            lambda payment_id: {"encontrado": True, "exitoso": True, "id": payment_id, "codigo_error": None},
        )
        monkeypatch.setattr(sockets.socketio, "emit", lambda *a, **k: None)

        payload = {"id": "evt_dup", "type": "payment", "data": {"id": "mp_wh_1"}}
        primero = client.post("/api/webhooks/mercadopago", json=payload, headers=headers)
        assert primero.status_code == 200

        segundo = client.post("/api/webhooks/mercadopago", json=payload, headers=headers)
        assert segundo.status_code == 200
        assert segundo.get_json()["duplicado"] is True

    def test_webhook_firma_invalida_da_401(self, client, session, pedido_pedidos, monkeypatch):
        """ESC-11: sin una firma x-signature válida, se rechaza sin consultar la API."""
        with client.application.app_context():
            self._crear_pago_pendiente(session, pedido_pedidos.id)

        monkeypatch.setattr(client.application.extensions["pasarela_pago"], "verificar_webhook", lambda **kw: False)
        respuesta = client.post(
            "/api/webhooks/mercadopago",
            json={"id": "evt_falso", "type": "payment", "data": {"id": "mp_wh_1"}},
        )
        assert respuesta.status_code == 401

    def test_webhook_no_verificable_contra_la_api_da_401(
        self, client, session, pedido_pedidos, monkeypatch
    ):
        with client.application.app_context():
            self._crear_pago_pendiente(session, pedido_pedidos.id)

        headers = self._headers_firma_valida(client, monkeypatch)
        monkeypatch.setattr(
            client.application.extensions["pasarela_pago"],
            "consultar_pago",
            lambda payment_id: {"encontrado": False, "exitoso": None, "id": None, "codigo_error": None},
        )
        respuesta = client.post(
            "/api/webhooks/mercadopago",
            json={"id": "evt_falso2", "type": "payment", "data": {"id": "mp_wh_1"}},
            headers=headers,
        )
        assert respuesta.status_code == 401


class TestFlujoCompletoPedidoPagoCocina:
    """
    RF-PAG-03 / HU-27 CA1/CA4: end-to-end pedido → pago → webhook → cocina.
    RF-PAG-03 ya se aplicó en el Paso 5 (PATCH exige estado_pago=CONFIRMADO);
    esta prueba solo confirma que el flujo completo lo dispara correctamente.
    """

    def test_flujo_completo(
        self,
        client,
        session,
        categoria_pollos,
        platillo_visible,
        sede_demo,
        token_recepcionista,
        usuario_recepcionista,
        monkeypatch,
    ):
        # 1. Crear pedido (invitado).
        respuesta_pedido = client.post(
            "/api/pedidos",
            json={
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": platillo_visible.id, "cantidad": 1}],
                "invitado_nombre": "Juan Pérez",
                "invitado_telefono": "987654321",
                "invitado_email": "juan@prueba.com",
            },
        )
        assert respuesta_pedido.status_code == 201
        pedido_id = respuesta_pedido.get_json()["id"]
        total = respuesta_pedido.get_json()["total"]

        # 2. Antes de cualquier pago, la cocina no puede avanzarlo (Paso 5, RF-PAG-03).
        bloqueado = client.patch(
            f"/api/pedidos/{pedido_id}/estado",
            headers=token_recepcionista,
            json={"estado": "EN_PREPARACION"},
        )
        assert bloqueado.status_code == 409

        # 3. Crear el intento de pago.
        monkeypatch.setattr(
            client.application.extensions["pasarela_pago"],
            "crear_pago",
            lambda **kw: {"id": "mp_e2e", "exitoso": True, "codigo_error": None},
        )
        respuesta_pago = client.post(
            f"/api/pedidos/{pedido_id}/pagos",
            headers={"X-Seguimiento-Token": respuesta_pedido.get_json()["token_seguimiento"]},
            json={"metodo": "TARJETA", "monto": total, "token_pago": {"token": "tkn_e2e", "payment_method_id": "visa", "installments": 1}},
        )
        assert respuesta_pago.status_code == 201
        assert respuesta_pago.get_json()["estado"] == "PENDIENTE"

        # 4. Simular la notificación (webhook) de Mercado Pago confirmando el pago.
        monkeypatch.setattr(client.application.extensions["pasarela_pago"], "verificar_webhook", lambda **kw: True)
        monkeypatch.setattr(
            client.application.extensions["pasarela_pago"],
            "consultar_pago",
            lambda payment_id: {"encontrado": True, "exitoso": True, "id": payment_id, "codigo_error": None},
        )
        monkeypatch.setattr(sockets.socketio, "emit", lambda *a, **k: None)

        respuesta_webhook = client.post(
            "/api/webhooks/mercadopago",
            json={"id": "evt_e2e", "type": "payment", "data": {"id": "mp_e2e"}},
            headers={"x-signature": FIRMA_VALIDA, "x-request-id": "req-e2e"},
        )
        assert respuesta_webhook.status_code == 200

        # 5. Ahora sí, la cocina puede avanzar el pedido.
        avance = client.patch(
            f"/api/pedidos/{pedido_id}/estado",
            headers=token_recepcionista,
            json={"estado": "EN_PREPARACION"},
        )
        assert avance.status_code == 200
        assert avance.get_json()["estado"] == "EN_PREPARACION"
