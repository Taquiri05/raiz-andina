"""Pruebas del contrato de pasarela de pago (ESC-16)."""

from app import sockets
from app.integrations.mercadopago import MercadoPagoPasarela
from app.integrations.pasarela_pago import PasarelaPago, crear_pasarela_configurada
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.services import pago_service


class PasarelaFalsa:
    """Implementación independiente del adaptador Mercado Pago."""

    def __init__(self, *, resultado_creacion=None, resultado_consulta=None):
        self.resultado_creacion = resultado_creacion or {
            "id": "falsa_1",
            "exitoso": None,
            "codigo_error": None,
        }
        self.resultado_consulta = resultado_consulta or {
            "encontrado": True,
            "exitoso": True,
            "codigo_error": None,
        }
        self.creaciones = []
        self.consultas = []
        self.verificaciones = []

    def crear_pago(self, **datos):
        self.creaciones.append(datos)
        return self.resultado_creacion

    def consultar_pago(self, payment_id):
        self.consultas.append(payment_id)
        return {**self.resultado_consulta, "id": payment_id}

    def verificar_webhook(self, **datos):
        self.verificaciones.append(datos)
        return True


def test_adaptador_mercadopago_implementa_el_contrato():
    assert isinstance(MercadoPagoPasarela(), PasarelaPago)


def test_pasarela_configurable_se_carga_sin_editar_la_fabrica():
    ruta_falsa = f"{PasarelaFalsa.__module__}.PasarelaFalsa"
    assert isinstance(crear_pasarela_configurada(ruta_falsa), PasarelaFalsa)


def test_pago_service_crea_intento_con_pasarela_falsa(app, pedido_pedidos):
    falsa = PasarelaFalsa()
    app.extensions["pasarela_pago"] = falsa

    with app.app_context():
        resultado = pago_service.crear_intento_pago(
            pedido_pedidos.id,
            {"metodo": "TARJETA", "monto": 38.50, "token_pago": {"token": "falso", "payment_method_id": "visa", "installments": 1}},
            token_seguimiento=pedido_pedidos.token_seguimiento,
        )

    assert resultado["estado"] == "PENDIENTE"
    assert falsa.creaciones[0]["referencia_externa"] == pedido_pedidos.codigo


def test_pago_service_confirma_webhook_con_pasarela_falsa(
    app, session, pedido_pedidos, monkeypatch
):
    falsa = PasarelaFalsa()
    app.extensions["pasarela_pago"] = falsa
    monkeypatch.setattr(sockets.socketio, "emit", lambda *_args, **_kwargs: None)

    with app.app_context():
        pago = Pago(
            pedido_id=pedido_pedidos.id,
            metodo="TARJETA",
            monto=38.50,
            estado="PENDIENTE",
            mp_payment_id="falsa_webhook_1",
        )
        session.add(pago)
        session.commit()

        resultado = pago_service.procesar_webhook_mercadopago(
            {"id": "evento_falso_1", "type": "payment", "data": {"id": "falsa_webhook_1"}},
            {"x-signature": "firma", "x-request-id": "request"},
        )

        assert resultado["estado"] == "CONFIRMADO"
        assert falsa.consultas == ["falsa_webhook_1"]
        assert falsa.verificaciones[0]["data_id"] == "falsa_webhook_1"
        assert session.get(Pago, pago.id).estado == "CONFIRMADO"
        assert session.get(Pedido, pedido_pedidos.id).estado_pago == "CONFIRMADO"
