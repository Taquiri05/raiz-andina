# =============================================================================
# backend/tests/unit/test_pago_service.py
# Pruebas unitarias — módulo Pagos (RF-PAG-01 a 03)
# Todas las llamadas a Mercado Pago se mockean con monkeypatch — nunca red real.
# Raíz Andina — IS-489 UNSCH 2026
# =============================================================================
import pytest

from app import sockets
from app.integrations.mercadopago import MercadoPagoError, MercadoPagoNoConfigurado
from app.services import pago_service
from app.utils.exceptions import ServiceError


def _datos_pago(monto=38.50, metodo="TARJETA", token_pago="tkn_test_123"):
    return {"metodo": metodo, "monto": monto, "token_pago": token_pago}


class TestCrearIntentoPago:
    """RF-PAG-01 / HU-26."""

    def test_pago_tarjeta_exitoso_queda_pendiente_hasta_el_webhook(
        self, app, pedido_pedidos, monkeypatch
    ):
        """
        Aunque Mercado Pago responda "approved" en el acto, el pago no se
        confirma de forma síncrona — solo la notificación (webhook) lo hace
        (arch. §8.1/§8.2).
        """
        monkeypatch.setattr(
            app.extensions["pasarela_pago"],
            "crear_pago",
            lambda **kw: {"id": "mp_test_1", "exitoso": True, "codigo_error": None},
        )
        with app.app_context():
            resultado = pago_service.crear_intento_pago(pedido_pedidos.id, _datos_pago(), token_seguimiento=pedido_pedidos.token_seguimiento)
            assert resultado["estado"] == "PENDIENTE"
            assert resultado["metodo"] == "TARJETA"

            from app.models.pago import Pago

            pago = Pago.query.filter_by(pedido_id=pedido_pedidos.id).first()
            assert pago.mp_payment_id == "mp_test_1"

    def test_pago_fallido_inmediato_queda_fallido_con_codigo_error(
        self, app, pedido_pedidos, monkeypatch
    ):
        monkeypatch.setattr(
            app.extensions["pasarela_pago"],
            "crear_pago",
            lambda **kw: {"id": "mp_test_2", "exitoso": False, "codigo_error": "cc_rejected_insufficient_amount"},
        )
        with app.app_context():
            resultado = pago_service.crear_intento_pago(pedido_pedidos.id, _datos_pago(), token_seguimiento=pedido_pedidos.token_seguimiento)
            assert resultado["estado"] == "FALLIDO"
            assert resultado["codigo_error"] == "cc_rejected_insufficient_amount"

    def test_reintento_tras_fallo_no_bloqueado(self, app, pedido_pedidos, monkeypatch):
        """HU-26 CA3: tras un pago fallido, se puede reintentar sin rehacer el pedido."""
        respuestas = iter(
            [
                {"id": "mp_fail", "exitoso": False, "codigo_error": "cc_rejected_other_reason"},
                {"id": "mp_ok", "exitoso": True, "codigo_error": None},
            ]
        )
        monkeypatch.setattr(app.extensions["pasarela_pago"], "crear_pago", lambda **kw: next(respuestas))

        with app.app_context():
            primero = pago_service.crear_intento_pago(pedido_pedidos.id, _datos_pago(), token_seguimiento=pedido_pedidos.token_seguimiento)
            segundo = pago_service.crear_intento_pago(pedido_pedidos.id, _datos_pago(), token_seguimiento=pedido_pedidos.token_seguimiento)

            assert primero["estado"] == "FALLIDO"
            assert segundo["estado"] == "PENDIENTE"

            from app.models.pago import Pago

            assert Pago.query.filter_by(pedido_id=pedido_pedidos.id).count() == 2

    def test_monto_cliente_se_ignora_y_se_cobra_el_total_del_pedido(
        self, app, pedido_pedidos, monkeypatch
    ):
        recibido = {}
        monkeypatch.setattr(
            app.extensions["pasarela_pago"],
            "crear_pago",
            lambda **kw: recibido.update(kw) or {
                "id": "mp_total_servidor",
                "exitoso": None,
                "codigo_error": None,
            },
        )

        with app.app_context():
            resultado = pago_service.crear_intento_pago(
                pedido_pedidos.id, _datos_pago(monto=99.99),
                token_seguimiento=pedido_pedidos.token_seguimiento,
            )
            assert recibido["monto"] == pytest.approx(38.50)

    def test_pedido_inexistente_404(self, app):
        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                pago_service.crear_intento_pago(9999, _datos_pago())
            assert exc.value.status_code == 404

    def test_pagoefectivo_no_exige_token_y_queda_pendiente(self, app, pedido_pedidos, monkeypatch):
        monkeypatch.setattr(
            app.extensions["pasarela_pago"],
            "crear_pago",
            lambda **kw: {"id": "mp_pe_1", "exitoso": None, "codigo_error": None},
        )
        with app.app_context():
            resultado = pago_service.crear_intento_pago(
                pedido_pedidos.id, _datos_pago(metodo="PAGOEFECTIVO", token_pago=None),
                token_seguimiento=pedido_pedidos.token_seguimiento,
            )
            assert resultado["estado"] == "PENDIENTE"

            from app.models.pago import Pago

            pago = Pago.query.filter_by(pedido_id=pedido_pedidos.id).first()
            assert pago.mp_payment_id == "mp_pe_1"

    def test_invitado_puede_pagar_su_pedido_con_token(
        self, app, pedido_pedidos, monkeypatch
    ):
        monkeypatch.setattr(
            app.extensions["pasarela_pago"],
            "crear_pago",
            lambda **kw: {"id": "mp_x", "exitoso": True, "codigo_error": None},
        )
        with app.app_context():
            resultado = pago_service.crear_intento_pago(
                pedido_pedidos.id, _datos_pago(), token_seguimiento=pedido_pedidos.token_seguimiento
            )
            assert resultado["estado"] == "PENDIENTE"

    def test_cliente_dueno_puede_pagar_su_pedido(
        self, app, pedido_pedidos_cliente, usuario_cliente, monkeypatch
    ):
        monkeypatch.setattr(
            app.extensions["pasarela_pago"],
            "crear_pago",
            lambda **kw: {"id": "mp_y", "exitoso": True, "codigo_error": None},
        )
        with app.app_context():
            resultado = pago_service.crear_intento_pago(
                pedido_pedidos_cliente.id, _datos_pago(), usuario_id=usuario_cliente.id
            )
            assert resultado["estado"] == "PENDIENTE"

    def test_otro_cliente_no_puede_pagar_pedido_ajeno(
        self, app, pedido_pedidos_cliente, monkeypatch
    ):
        def _fallar(**kw):
            raise AssertionError("No debía llamar a Mercado Pago: el pedido no es de este cliente.")

        monkeypatch.setattr(app.extensions["pasarela_pago"], "crear_pago", _fallar)

        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                pago_service.crear_intento_pago(
                    pedido_pedidos_cliente.id, _datos_pago(), usuario_id=99999
                )
            assert exc.value.status_code == 403

    def test_mercadopago_no_configurado_da_503(self, app, pedido_pedidos, monkeypatch):
        def _sin_llaves(**kw):
            raise MercadoPagoNoConfigurado("MP_ACCESS_TOKEN no está configurado.")

        monkeypatch.setattr(app.extensions["pasarela_pago"], "crear_pago", _sin_llaves)

        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                pago_service.crear_intento_pago(pedido_pedidos.id, _datos_pago(), token_seguimiento=pedido_pedidos.token_seguimiento)
            assert exc.value.status_code == 503

    def test_error_de_red_con_mercadopago_conserva_un_solo_intento(self, app, pedido_pedidos, monkeypatch):
        def _sin_red(**kw):
            raise MercadoPagoError("timeout")

        monkeypatch.setattr(app.extensions["pasarela_pago"], "crear_pago", _sin_red)

        with app.app_context():
            primero = pago_service.crear_intento_pago(
                pedido_pedidos.id, _datos_pago(), token_seguimiento=pedido_pedidos.token_seguimiento
            )
            segundo = pago_service.crear_intento_pago(
                pedido_pedidos.id, _datos_pago(), token_seguimiento=pedido_pedidos.token_seguimiento
            )
            assert primero["estado"] == "PENDIENTE"
            assert segundo["id"] == primero["id"]

    def test_respuesta_nunca_incluye_datos_de_tarjeta(self, app, pedido_pedidos, monkeypatch):
        """RNF-09: solo se guarda el id de Mercado Pago, nunca número/CVV/expiración."""
        monkeypatch.setattr(
            app.extensions["pasarela_pago"],
            "crear_pago",
            lambda **kw: {"id": "mp_z", "exitoso": True, "codigo_error": None},
        )
        with app.app_context():
            resultado = pago_service.crear_intento_pago(pedido_pedidos.id, _datos_pago(), token_seguimiento=pedido_pedidos.token_seguimiento)
            claves_prohibidas = {"numero_tarjeta", "card_number", "cvv", "cvc", "expiracion", "fecha_expiracion"}
            assert claves_prohibidas.isdisjoint(resultado.keys())


class TestProcesarWebhookMercadoPago:
    """RF-PAG-02 / HU-27."""

    FIRMA_VALIDA = "ts=1704908010,v1=firma_de_prueba"

    def _crear_pago_pendiente(self, session, pedido_pedidos, mp_payment_id="mp_webhook_1"):
        from app.models.pago import Pago

        pago = Pago(
            pedido_id=pedido_pedidos.id,
            metodo="TARJETA",
            monto=38.50,
            estado="PENDIENTE",
            mp_payment_id=mp_payment_id,
        )
        session.add(pago)
        session.commit()
        return pago.id

    def _payload(self, evento_id="evt_1", tipo="payment", mp_payment_id="mp_webhook_1"):
        return {
            "id": evento_id,
            "type": tipo,
            "data": {"id": mp_payment_id},
        }

    def _headers_firma_valida(self, app, monkeypatch):
        """La firma real se valida en `mercadopago.verificar_webhook` (unit
        tests propios más abajo) — acá se mockea a `True` para probar el resto
        del flujo del servicio sin acoplarlo al detalle del HMAC."""
        monkeypatch.setattr(app.extensions["pasarela_pago"], "verificar_webhook", lambda **kw: True)
        return {"x-signature": self.FIRMA_VALIDA, "x-request-id": "req-1"}

    def test_webhook_confirma_pago_y_pedido(self, app, session, pedido_pedidos, monkeypatch):
        with app.app_context():
            pago_id = self._crear_pago_pendiente(session, pedido_pedidos)
            headers = self._headers_firma_valida(app, monkeypatch)

            monkeypatch.setattr(
                app.extensions["pasarela_pago"],
                "consultar_pago",
                lambda payment_id: {"encontrado": True, "exitoso": True, "id": payment_id, "codigo_error": None},
            )
            emitidos = []
            monkeypatch.setattr(
                sockets.socketio, "emit", lambda *a, **k: emitidos.append((a, k))
            )

            resultado = pago_service.procesar_webhook_mercadopago(self._payload(), headers)
            assert resultado["estado"] == "CONFIRMADO"

            from app.models.pago import Pago
            from app.models.pedido import Pedido

            pago = Pago.query.get(pago_id)
            assert pago.estado == "CONFIRMADO"
            assert pago.confirmado_at is not None

            pedido = Pedido.query.get(pedido_pedidos.id)
            assert pedido.estado_pago == "CONFIRMADO"
            assert pedido.pagado_at is not None

            # La confirmación emite 3 veces: "pedido_actualizado" al cliente
            # (room del pedido) y al tablero de cocina (room de la sede,
            # RF-KDS-05), más "nuevo_pedido" al tablero de cocina (HU-31 CA4).
            assert len(emitidos) == 3
            eventos_emitidos = [args[0] for args, _ in emitidos]
            assert eventos_emitidos.count("pedido_actualizado") == 2
            assert eventos_emitidos.count("nuevo_pedido") == 1
            for args, _ in emitidos:
                if args[0] == "pedido_actualizado":
                    assert args[1]["estado_pago"] == "CONFIRMADO"

    def test_webhook_registra_fila_en_webhook_eventos(self, app, session, pedido_pedidos, monkeypatch):
        with app.app_context():
            self._crear_pago_pendiente(session, pedido_pedidos)
            headers = self._headers_firma_valida(app, monkeypatch)
            monkeypatch.setattr(
                app.extensions["pasarela_pago"],
                "consultar_pago",
                lambda payment_id: {"encontrado": True, "exitoso": True, "id": payment_id, "codigo_error": None},
            )
            monkeypatch.setattr(sockets.socketio, "emit", lambda *a, **k: None)

            pago_service.procesar_webhook_mercadopago(self._payload(), headers)

            from app.models.webhook_evento import WebhookEvento

            evento = WebhookEvento.query.filter_by(evento_id="evt_1").first()
            assert evento is not None
            assert evento.procesado is True
            assert evento.tipo == "payment"

    def test_webhook_duplicado_no_reprocesa(self, app, session, pedido_pedidos, monkeypatch):
        """HU-27 CA2: el mismo evento_id llega dos veces -> solo se procesa una."""
        with app.app_context():
            self._crear_pago_pendiente(session, pedido_pedidos)
            headers = self._headers_firma_valida(app, monkeypatch)
            monkeypatch.setattr(
                app.extensions["pasarela_pago"],
                "consultar_pago",
                lambda payment_id: {"encontrado": True, "exitoso": True, "id": payment_id, "codigo_error": None},
            )
            monkeypatch.setattr(sockets.socketio, "emit", lambda *a, **k: None)

            pago_service.procesar_webhook_mercadopago(self._payload(), headers)

            def _fallar_si_se_llama(payment_id):
                raise AssertionError("No debía re-verificar un evento ya procesado.")

            monkeypatch.setattr(app.extensions["pasarela_pago"], "consultar_pago", _fallar_si_se_llama)

            resultado = pago_service.procesar_webhook_mercadopago(self._payload(), headers)
            assert resultado["duplicado"] is True

            from app.models.webhook_evento import WebhookEvento

            assert WebhookEvento.query.filter_by(evento_id="evt_1").count() == 1

    def test_webhook_firma_invalida_se_rechaza_sin_consultar_mercadopago(
        self, app, session, pedido_pedidos, monkeypatch
    ):
        """ESC-11: firma x-signature inválida -> 401 sin siquiera consultar la API."""
        with app.app_context():
            pago_id = self._crear_pago_pendiente(session, pedido_pedidos)
            monkeypatch.setattr(
                app.extensions["pasarela_pago"], "verificar_webhook", lambda **kw: False
            )

            def _fallar_si_se_llama(payment_id):
                raise AssertionError("No debía consultar Mercado Pago con una firma inválida.")

            monkeypatch.setattr(app.extensions["pasarela_pago"], "consultar_pago", _fallar_si_se_llama)

            with pytest.raises(ServiceError) as exc:
                pago_service.procesar_webhook_mercadopago(
                    self._payload(), {"x-signature": "ts=1,v1=firma_falsa", "x-request-id": "req-x"}
                )
            assert exc.value.status_code == 401

            from app.models.pago import Pago
            from app.models.pedido import Pedido

            assert Pago.query.get(pago_id).estado == "PENDIENTE"
            assert Pedido.query.get(pedido_pedidos.id).estado_pago == "PENDIENTE"

    def test_webhook_no_verificable_contra_la_api_se_rechaza_sin_tocar_nada(
        self, app, session, pedido_pedidos, monkeypatch
    ):
        """ESC-11: firma válida pero Mercado Pago no confirma el pago -> se rechaza igual."""
        with app.app_context():
            pago_id = self._crear_pago_pendiente(session, pedido_pedidos)
            headers = self._headers_firma_valida(app, monkeypatch)
            monkeypatch.setattr(
                app.extensions["pasarela_pago"],
                "consultar_pago",
                lambda payment_id: {"encontrado": False, "exitoso": None, "id": None, "codigo_error": None},
            )

            with pytest.raises(ServiceError) as exc:
                pago_service.procesar_webhook_mercadopago(self._payload(), headers)
            assert exc.value.status_code == 401

            from app.models.pago import Pago
            from app.models.pedido import Pedido
            from app.models.webhook_evento import WebhookEvento

            assert Pago.query.get(pago_id).estado == "PENDIENTE"
            assert Pedido.query.get(pedido_pedidos.id).estado_pago == "PENDIENTE"

            evento = WebhookEvento.query.filter_by(evento_id="evt_1").first()
            assert evento is not None
            assert evento.procesado is False
            assert evento.error is not None

    def test_webhook_sin_mercadopago_configurado_pide_reintento(
        self, app, session, pedido_pedidos, monkeypatch
    ):
        def _sin_llaves(payment_id):
            raise MercadoPagoNoConfigurado("sin llaves")

        with app.app_context():
            self._crear_pago_pendiente(session, pedido_pedidos)
            headers = self._headers_firma_valida(app, monkeypatch)
            monkeypatch.setattr(app.extensions["pasarela_pago"], "consultar_pago", _sin_llaves)

            with pytest.raises(ServiceError) as exc:
                pago_service.procesar_webhook_mercadopago(self._payload(), headers)
            assert exc.value.status_code == 503

    def test_webhook_indica_fallo_no_toca_estado_pago_del_pedido(
        self, app, session, pedido_pedidos, monkeypatch
    ):
        with app.app_context():
            pago_id = self._crear_pago_pendiente(session, pedido_pedidos)
            headers = self._headers_firma_valida(app, monkeypatch)
            monkeypatch.setattr(
                app.extensions["pasarela_pago"],
                "consultar_pago",
                lambda payment_id: {
                    "encontrado": True,
                    "exitoso": False,
                    "id": payment_id,
                    "codigo_error": "cc_rejected_call_for_authorize",
                },
            )

            resultado = pago_service.procesar_webhook_mercadopago(
                self._payload(evento_id="evt_2"), headers
            )
            assert resultado["estado"] == "FALLIDO"

            from app.models.pago import Pago
            from app.models.pedido import Pedido

            assert Pago.query.get(pago_id).codigo_error == "cc_rejected_call_for_authorize"
            assert Pedido.query.get(pedido_pedidos.id).estado_pago == "PENDIENTE"

    def test_webhook_pagoefectivo_confirma_por_mp_payment_id(
        self, app, session, pedido_pedidos, monkeypatch
    ):
        from app.models.pago import Pago

        with app.app_context():
            pago = Pago(
                pedido_id=pedido_pedidos.id,
                metodo="PAGOEFECTIVO",
                monto=38.50,
                estado="PENDIENTE",
                mp_payment_id="mp_webhook_pe",
            )
            session.add(pago)
            session.commit()

            headers = self._headers_firma_valida(app, monkeypatch)
            monkeypatch.setattr(
                app.extensions["pasarela_pago"],
                "consultar_pago",
                lambda payment_id: {"encontrado": True, "exitoso": True, "id": payment_id, "codigo_error": None},
            )
            monkeypatch.setattr(sockets.socketio, "emit", lambda *a, **k: None)

            resultado = pago_service.procesar_webhook_mercadopago(
                self._payload(evento_id="evt_pe", mp_payment_id="mp_webhook_pe"), headers
            )
            assert resultado["estado"] == "CONFIRMADO"

    def test_webhook_sin_pago_conocido_no_lanza_error(self, app, session, pedido_pedidos, monkeypatch):
        with app.app_context():
            headers = self._headers_firma_valida(app, monkeypatch)
            monkeypatch.setattr(
                app.extensions["pasarela_pago"],
                "consultar_pago",
                lambda payment_id: {"encontrado": True, "exitoso": True, "id": payment_id, "codigo_error": None},
            )
            resultado = pago_service.procesar_webhook_mercadopago(
                self._payload(evento_id="evt_huerfano", mp_payment_id="mp_no_existe"), headers
            )
            assert "pago_id" not in resultado

            from app.models.webhook_evento import WebhookEvento

            evento = WebhookEvento.query.filter_by(evento_id="evt_huerfano").first()
            assert evento is not None
            assert evento.error is not None

    def test_webhook_sin_id_de_evento_rechaza_400(self, app):
        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                pago_service.procesar_webhook_mercadopago({"type": "payment"}, {})
            assert exc.value.status_code == 400

            from app.models.webhook_evento import WebhookEvento

            assert WebhookEvento.query.count() == 0

    def test_confirmar_pago_es_idempotente(self, app, session, pedido_pedidos, monkeypatch):
        """RNF-10/ESC-13: confirmar un pago ya confirmado no lo vuelve a tocar."""
        with app.app_context():
            from app.models.pago import Pago
            from datetime import datetime

            pago_id = self._crear_pago_pendiente(session, pedido_pedidos)
            pago = Pago.query.get(pago_id)
            pago.estado = "CONFIRMADO"
            momento_original = datetime(2020, 1, 1, 12, 0, 0)
            pago.confirmado_at = momento_original
            session.commit()

            pago_service._confirmar_pago(pago)

            assert pago.confirmado_at == momento_original


class TestVerificarFirmaWebhook:
    """Verificación de `x-signature` (ESC-11), independiente del servicio."""

    def test_firma_valida_retorna_true(self, app):
        from app.integrations import mercadopago
        import hashlib
        import hmac

        with app.app_context():
            app.config["MP_WEBHOOK_SECRET"] = "secreto_test"
            manifiesto = "id:mp_1;request-id:req-1;ts:1700000000;"
            firma = hmac.new(b"secreto_test", manifiesto.encode(), hashlib.sha256).hexdigest()

            assert mercadopago.verificar_firma_webhook(
                x_signature=f"ts=1700000000,v1={firma}",
                x_request_id="req-1",
                data_id="mp_1",
            )

    def test_firma_invalida_retorna_false(self, app):
        from app.integrations import mercadopago

        with app.app_context():
            app.config["MP_WEBHOOK_SECRET"] = "secreto_test"
            assert not mercadopago.verificar_firma_webhook(
                x_signature="ts=1700000000,v1=firma_incorrecta",
                x_request_id="req-1",
                data_id="mp_1",
            )

    def test_sin_secreto_configurado_retorna_false(self, app):
        from app.integrations import mercadopago

        with app.app_context():
            app.config["MP_WEBHOOK_SECRET"] = None
            assert not mercadopago.verificar_firma_webhook(
                x_signature="ts=1700000000,v1=cualquiera",
                x_request_id="req-1",
                data_id="mp_1",
            )

    def test_sin_cabecera_retorna_false(self, app):
        from app.integrations import mercadopago

        with app.app_context():
            app.config["MP_WEBHOOK_SECRET"] = "secreto_test"
            assert not mercadopago.verificar_firma_webhook(
                x_signature=None, x_request_id="req-1", data_id="mp_1"
            )
