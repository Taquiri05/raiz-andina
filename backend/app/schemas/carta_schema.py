"""Schemas Marshmallow para el módulo de carta digital."""
from marshmallow import Schema, fields, validate


class CategoriaCreateSchema(Schema):
    """Schema para creación de categoría."""

    nombre = fields.Str(required=True, validate=validate.Length(min=2, max=100))
    descripcion = fields.Str(allow_none=True)
    # Solo SUPER_ADMIN la indica; un ADMIN_SEDE siempre crea en su propia sede.
    sede_id = fields.Int(allow_none=True)


class CategoriaUpdateSchema(Schema):
    """Schema para edición de categoría (renombrar, descripción, ocultar o mostrar)."""

    nombre = fields.Str(validate=validate.Length(min=2, max=100))
    descripcion = fields.Str(allow_none=True)
    activo = fields.Bool()


class CategoriaOrdenSchema(Schema):
    """Orden completo de las categorías de una sede."""

    ids = fields.List(fields.Int(), required=True, validate=validate.Length(min=1, max=100))
    sede_id = fields.Int(allow_none=True)


class PlatilloCreateSchema(Schema):
    """Schema para creación de platillo."""

    nombre = fields.Str(required=True, validate=validate.Length(min=2, max=150))
    descripcion = fields.Str(allow_none=True)
    precio = fields.Decimal(required=True, places=2, validate=validate.Range(min=0.01))
    imagen_url = fields.Str(allow_none=True, validate=validate.Length(max=500))
    categoria_id = fields.Int(required=True)
    # Solo tiene efecto para SUPER_ADMIN: un ADMIN_SEDE siempre crea en su
    # propia sede, ignorando este valor (ESC-09, ver carta_service.crear_platillo).
    sede_id = fields.Int(allow_none=True)


class PlatilloUpdateSchema(Schema):
    """Schema para edición parcial de platillo."""

    nombre = fields.Str(validate=validate.Length(min=2, max=150))
    descripcion = fields.Str(allow_none=True)
    precio = fields.Decimal(places=2, validate=validate.Range(min=0.01))
    imagen_url = fields.Str(allow_none=True, validate=validate.Length(max=500))
    categoria_id = fields.Int()


class PlatilloEstadoSchema(Schema):
    """Schema para activar/desactivar platillo."""

    activo = fields.Bool(required=True)


class PlatilloAgotadoSchema(Schema):
    """Schema para marcar/desmarcar un platillo como agotado manualmente (RF-MEN-05)."""

    agotado_manual = fields.Bool(required=True)
