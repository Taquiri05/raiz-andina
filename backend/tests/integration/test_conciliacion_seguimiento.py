"""P7: el seguimiento de un pedido con pago pendiente concilia contra Mercado Pago (respaldo del webhook)."""
import pytest

from app import sockets
from app.core.events import subscribe
from app.models.pago import Pago
from app.modules.pagos.application.ports import PagoGatewayError


class _PasarelaSimulada:
    def __init__(self):
        self.llamadas = []
        self.respuesta = {"encontrado": True, "exitoso": None}
        self.error = None

    def consultar_pago(self, payment_id):
        self.llamadas.append(payment_id)
        if self.error:
            raise self.error
        return {**self.respuesta, "id": payment_id}

    def crear_pago(self, **datos):
        pytest.fail("El seguimiento no debe iniciar un pago.")

    def verificar_webhook(self, **datos):
        return False


@pytest.fixture
def mp(client, monkeypatch):
    """Mercado Pago simulado: cuenta consultas y devuelve la respuesta configurada."""
    simulada = _PasarelaSimulada()
    monkeypatch.setitem(client.application.extensions, "pasarela_pago", simulada)
    monkeypatch.setattr(sockets.socketio, "emit", lambda *a, **k: None)
    client.application.extensions["redis"].flushall()
    return simulada


@pytest.fixture
def confirmaciones():
    recibidas = []
    retirar = subscribe("pago_confirmado", lambda d: recibidas.append(d["pedido_id"]))
    yield recibidas
    retirar()


def _con_pago_pendiente(session, pedido_id, mp_payment_id="mp_seg"):
    pago = Pago(pedido_id=pedido_id, metodo="TARJETA", monto=38.50, estado="PENDIENTE", mp_payment_id=mp_payment_id)
    session.add(pago)
    session.commit()
    return pago.id


def _seguimiento(client, pedido):
    respuesta = client.get(
        f"/api/pedidos/estado/{pedido.codigo}", headers={"X-Seguimiento-Token": pedido.token_seguimiento}
    )
    assert respuesta.status_code == 200
    return respuesta.get_json()


def _liberar_limite(client):
    client.application.extensions["redis"].flushall()


def _firmar_webhook(client, monkeypatch):
    monkeypatch.setattr(client.application.extensions["pasarela_pago"], "verificar_webhook", lambda **kw: True)


def _enviar_webhook(client, evento_id):
    return client.post(
        "/api/webhooks/mercadopago",
        json={"id": evento_id, "type": "payment", "data": {"id": "mp_seg"}},
        headers={"x-signature": "ts=1,v1=x", "x-request-id": "req"},
    )


class TestConciliacionBajoDemanda:
    def test_aprobado_confirma_el_pedido_y_emite_el_evento_normal(self, client, session, pedido_pedidos, mp, confirmaciones):
        pago_id = _con_pago_pendiente(session, pedido_pedidos.id)
        mp.respuesta = {"encontrado": True, "exitoso": True}

        datos = _seguimiento(client, pedido_pedidos)

        assert datos["estado_pago"] == "CONFIRMADO"
        assert datos["ultimo_pago"]["estado"] == "CONFIRMADO"
        assert session.get(Pago, pago_id).comprobante_numero
        assert confirmaciones == [pedido_pedidos.id]

    def test_rechazado_marca_el_pago_fallido_y_el_pedido_sigue_pagable(self, client, session, pedido_pedidos, mp):
        _con_pago_pendiente(session, pedido_pedidos.id)
        mp.respuesta = {"encontrado": True, "exitoso": False, "codigo_error": "cc_rejected_other_reason"}

        datos = _seguimiento(client, pedido_pedidos)

        assert datos["estado_pago"] == "PENDIENTE"
        assert datos["ultimo_pago"]["estado"] == "FALLIDO"

    def test_pendiente_en_mercadopago_mantiene_el_pedido_pendiente(self, client, session, pedido_pedidos, mp, confirmaciones):
        _con_pago_pendiente(session, pedido_pedidos.id)

        datos = _seguimiento(client, pedido_pedidos)

        assert (datos["estado_pago"], datos["ultimo_pago"]["estado"]) == ("PENDIENTE", "PENDIENTE")
        assert mp.llamadas == ["mp_seg"] and confirmaciones == []

    def test_mercadopago_caido_no_produce_error_visible(self, client, session, pedido_pedidos, mp):
        _con_pago_pendiente(session, pedido_pedidos.id)
        mp.error = PagoGatewayError("timeout")

        datos = _seguimiento(client, pedido_pedidos)

        assert (datos["estado_pago"], datos["ultimo_pago"]["estado"]) == ("PENDIENTE", "PENDIENTE")

    def test_error_inesperado_tampoco_rompe_el_seguimiento(self, client, session, pedido_pedidos, mp):
        _con_pago_pendiente(session, pedido_pedidos.id)
        mp.error = RuntimeError("fallo inesperado")

        assert _seguimiento(client, pedido_pedidos)["estado_pago"] == "PENDIENTE"

    def test_limite_de_frecuencia_una_consulta_cada_5_segundos(self, client, session, pedido_pedidos, mp):
        _con_pago_pendiente(session, pedido_pedidos.id)

        for _ in range(4):
            _seguimiento(client, pedido_pedidos)
        assert len(mp.llamadas) == 1

        _liberar_limite(client)  # equivale a que pasen los 5 s
        _seguimiento(client, pedido_pedidos)
        assert len(mp.llamadas) == 2

    def test_webhook_y_conciliacion_no_confirman_dos_veces(self, client, session, pedido_pedidos, mp, confirmaciones, monkeypatch):
        _con_pago_pendiente(session, pedido_pedidos.id)
        mp.respuesta = {"encontrado": True, "exitoso": True}
        _firmar_webhook(client, monkeypatch)

        assert _seguimiento(client, pedido_pedidos)["estado_pago"] == "CONFIRMADO"
        assert _enviar_webhook(client, "evt_doble").status_code == 200
        _liberar_limite(client)
        assert _seguimiento(client, pedido_pedidos)["estado_pago"] == "CONFIRMADO"

        assert confirmaciones == [pedido_pedidos.id]
        assert Pago.query.filter_by(pedido_id=pedido_pedidos.id).count() == 1

    def test_webhook_primero_y_conciliacion_despues_es_idempotente(self, client, session, pedido_pedidos, mp, confirmaciones, monkeypatch):
        _con_pago_pendiente(session, pedido_pedidos.id)
        mp.respuesta = {"encontrado": True, "exitoso": True}
        _firmar_webhook(client, monkeypatch)

        _enviar_webhook(client, "evt_primero")
        llamadas_webhook = len(mp.llamadas)
        datos = _seguimiento(client, pedido_pedidos)

        assert datos["estado_pago"] == "CONFIRMADO"
        assert len(mp.llamadas) == llamadas_webhook  # ya confirmado: la conciliación ni consulta a MP
        assert confirmaciones == [pedido_pedidos.id]

    def test_pedido_sin_pago_no_consulta_a_mercadopago(self, client, session, pedido_pedidos, mp):
        assert _seguimiento(client, pedido_pedidos)["ultimo_pago"] is None
        assert mp.llamadas == []

    def test_intento_sin_id_de_proveedor_no_se_consulta(self, client, session, pedido_pedidos, mp):
        session.add(Pago(pedido_id=pedido_pedidos.id, metodo="TARJETA", monto=38.50, estado="PENDIENTE"))
        session.commit()

        _seguimiento(client, pedido_pedidos)

        assert mp.llamadas == []
