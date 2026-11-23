"""Validación HTTP de Atención en mesa."""
from marshmallow import Schema, fields, validate


class AbrirCuentaSchema(Schema):
    mesa_id = fields.Int(required=True, validate=validate.Range(min=1))
    reserva_id = fields.Int(load_default=None, allow_none=True, validate=validate.Range(min=1))
    confirmar_aviso_reserva = fields.Bool(load_default=False)


class ItemMesaSchema(Schema):
    producto_id = fields.Int(required=True, validate=validate.Range(min=1))
    cantidad = fields.Int(required=True, validate=validate.Range(min=1, max=50))
    nota = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=150))


class PedidoMesaSchema(Schema):
    items = fields.List(
        fields.Nested(ItemMesaSchema), required=True, validate=validate.Length(min=1, max=50)
    )
    notas = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=300))


class CierreCuentaSchema(Schema):
    metodo = fields.Str(required=True)
