"""Pasarela sin red, exclusiva del servidor iniciado por Playwright."""
from uuid import uuid4

from app.modules.pagos.application.ports import PagoGatewayError


class PasarelaE2E:
    def crear_pago(self, *, token_o_dato, **datos):
        token = token_o_dato["token"]
        if token not in ("e2e-pendiente", "e2e-rechazado"):
            raise PagoGatewayError("Token de prueba E2E desconocido.")
        return {
            "id": f"dev-{uuid4().hex}",
            "exitoso": False if token == "e2e-rechazado" else None,
            "codigo_error": "cc_rejected_insufficient_amount" if token == "e2e-rechazado" else None,
        }

    def consultar_pago(self, payment_id):
        return {"id": payment_id, "encontrado": False}

    def verificar_webhook(self, **datos):
        return False
