"""Validación HTTP de Fidelización."""
from marshmallow import Schema, fields, validate


class CanjeSchema(Schema):
    catalogo_id = fields.Int(required=True, validate=validate.Range(min=1))


class ValidarCuponSchema(Schema):
    codigo = fields.Str(required=True, validate=validate.Length(min=3, max=20))
    subtotal = fields.Decimal(required=True, places=2, validate=validate.Range(min=0))


class ItemCatalogoSchema(Schema):
    nombre = fields.Str(required=True, validate=validate.Length(min=2, max=80))
    puntos_requeridos = fields.Int(required=True, validate=validate.Range(min=1, max=1_000_000))
    tipo_descuento = fields.Str(required=True, validate=validate.OneOf(("MONTO", "PORCENTAJE")))
    valor = fields.Decimal(required=True, places=2, validate=validate.Range(min=0, min_inclusive=False))
    monto_minimo_pedido = fields.Decimal(places=2, validate=validate.Range(min=0))
    vigencia_dias = fields.Int(required=True, validate=validate.Range(min=1, max=3650))
    nivel_minimo = fields.Str(validate=validate.OneOf(("BRONCE", "PLATA", "ORO")))
    activo = fields.Bool()


class NivelesSchema(Schema):
    puntos_por_sol = fields.Decimal(places=2, validate=validate.Range(min=0, min_inclusive=False))
    nivel_plata_min = fields.Int(validate=validate.Range(min=1))
    nivel_oro_min = fields.Int(validate=validate.Range(min=2))
    multiplicador_plata = fields.Decimal(places=2, validate=validate.Range(min=1))
    multiplicador_oro = fields.Decimal(places=2, validate=validate.Range(min=1))
