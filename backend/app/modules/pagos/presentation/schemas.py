"""Schemas Marshmallow para el módulo de Pagos (RF-PAG-01)."""
from marshmallow import Schema, ValidationError, fields, validate, validates_schema

METODOS_PAGO = ("TARJETA", "YAPE", "PAGOEFECTIVO")
METODOS_QUE_REQUIEREN_TOKEN = ("TARJETA", "YAPE")


class PagoCreateSchema(Schema):
    """
    Schema para POST /api/pedidos/:id/pagos.

    `monto` se mantiene por compatibilidad del payload, pero se ignora: el
    cargo y la fila de pago siempre toman `pedidos.total` en el servidor.
    `token_pago` es lo que arma el Payment Brick de Mercado Pago
    en el frontend: un token de tarjeta/Yape, o solo el `payment_method_id`
    para PagoEfectivo (que no se tokeniza) — se pasa tal cual al adaptador
    (`app.integrations.mercadopago.crear_pago`), por eso es un campo libre
    (`Raw`, no una forma fija): su contenido exacto depende del método y lo
    define el SDK de Mercado Pago, no este backend.
    """

    metodo = fields.Str(required=True, validate=validate.OneOf(METODOS_PAGO))
    monto = fields.Decimal(required=True, places=2, validate=validate.Range(min=0.01))
    token_pago = fields.Raw(allow_none=True)

    @validates_schema
    def _validar_token_pago_si_corresponde(self, datos, **kwargs):
        if datos.get("metodo") in METODOS_QUE_REQUIEREN_TOKEN and not datos.get("token_pago"):
            raise ValidationError(
                "token_pago es obligatorio para tarjeta o Yape (dato del Payment Brick de Mercado Pago).",
                field_name="token_pago",
            )
