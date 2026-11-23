"""Esquemas de entrada del módulo Inventario."""
from marshmallow import Schema, fields, validate

from app.modules.inventario.domain import CATEGORIAS_INSUMO, TIPOS_MOVIMIENTO, UNIDADES_INSUMO


class InsumoCreateSchema(Schema):
    nombre = fields.Str(required=True, validate=validate.Length(min=2, max=80))
    unidad = fields.Str(required=True, validate=validate.OneOf(UNIDADES_INSUMO))
    stock_actual = fields.Decimal(required=True, places=3, as_string=True, validate=validate.Range(min=0))
    stock_minimo = fields.Decimal(required=True, places=3, as_string=True, validate=validate.Range(min=0))
    categoria = fields.Str(allow_none=True, validate=validate.OneOf(CATEGORIAS_INSUMO))
    costo_unitario = fields.Decimal(places=4, as_string=True, allow_none=True, validate=validate.Range(min=0))
    sede_id = fields.Int(allow_none=True)


class InsumoUpdateSchema(Schema):
    nombre = fields.Str(validate=validate.Length(min=2, max=80))
    unidad = fields.Str(validate=validate.OneOf(UNIDADES_INSUMO))
    stock_minimo = fields.Decimal(places=3, as_string=True, validate=validate.Range(min=0))
    activo = fields.Bool()
    categoria = fields.Str(allow_none=True, validate=validate.OneOf(CATEGORIAS_INSUMO))


class ReposicionSchema(Schema):
    cantidad = fields.Decimal(required=True, places=3, as_string=True, validate=validate.Range(min=0.001))
    costo_unitario = fields.Decimal(places=4, as_string=True, allow_none=True, validate=validate.Range(min=0))
    motivo = fields.Str(validate=validate.Length(max=200))


class AjusteSchema(Schema):
    stock_actual = fields.Decimal(required=True, places=3, as_string=True, validate=validate.Range(min=0))
    motivo = fields.Str(required=True, validate=validate.Length(min=3, max=200))


class IngredienteSchema(Schema):
    insumo_id = fields.Int(required=True)
    cantidad = fields.Decimal(required=True, places=3, as_string=True, validate=validate.Range(min=0.001))


class RecetaSchema(Schema):
    ingredientes = fields.List(fields.Nested(IngredienteSchema), required=True)


class ItemDesdeCartaSchema(Schema):
    producto_id = fields.Int(required=True)
    unidad = fields.Str(load_default="UNIDAD", validate=validate.OneOf(("UNIDAD", "L")))
    cantidad_receta = fields.Decimal(places=3, as_string=True, validate=validate.Range(min=0.001))
    costo_unitario = fields.Decimal(places=4, as_string=True, allow_none=True, validate=validate.Range(min=0))
    stock_actual = fields.Decimal(required=True, places=3, as_string=True, validate=validate.Range(min=0))
    stock_minimo = fields.Decimal(required=True, places=3, as_string=True, validate=validate.Range(min=0))


class DesdeCartaSchema(Schema):
    categoria_id = fields.Int(allow_none=True)
    items = fields.List(fields.Nested(ItemDesdeCartaSchema), required=True, validate=validate.Length(min=1, max=100))
    sede_id = fields.Int(allow_none=True)


class ItemLoteSchema(Schema):
    nombre = fields.Str(required=True, validate=validate.Length(min=2, max=80))
    unidad = fields.Str(required=True, validate=validate.OneOf(UNIDADES_INSUMO))
    categoria = fields.Str(allow_none=True, validate=validate.OneOf(CATEGORIAS_INSUMO))
    stock_actual = fields.Decimal(required=True, places=3, as_string=True, validate=validate.Range(min=0))
    stock_minimo = fields.Decimal(required=True, places=3, as_string=True, validate=validate.Range(min=0))
    costo_unitario = fields.Decimal(places=4, as_string=True, allow_none=True, validate=validate.Range(min=0))


class InsumosLoteSchema(Schema):
    items = fields.List(fields.Nested(ItemLoteSchema), required=True, validate=validate.Length(min=1, max=100))
    sede_id = fields.Int(allow_none=True)
