"""Schemas Marshmallow para el módulo de Pagos (RF-PAG-01)."""
from marshmallow import Schema, ValidationError, fields, validate, validates_schema

from app.modules.pagos.application.ports import METODOS_NUEVOS_EN_LINEA, error_token_pago

METODOS_PAGO = METODOS_NUEVOS_EN_LINEA


class PagoCreateSchema(Schema):
    """
    Schema para POST /api/pedidos/:id/pagos.

    `monto` se mantiene por compatibilidad del payload, pero se ignora: el
    cargo y la fila de pago siempre toman `pedidos.total` en el servidor.
    `token_pago` es lo que arma el Payment Brick de Mercado Pago
    en el frontend para tarjeta o Yape. Su contenido exacto depende del método
    y lo define el SDK de Mercado Pago.
    """

    metodo = fields.Str(required=True, validate=validate.OneOf(METODOS_PAGO))
    monto = fields.Decimal(required=True, places=2, validate=validate.Range(min=0.01))
    token_pago = fields.Raw(allow_none=True)

    @validates_schema
    def _validar_token_pago(self, datos, **kwargs):
        if error := error_token_pago(datos.get("metodo"), datos.get("token_pago")):
            raise ValidationError(error, field_name="token_pago")
