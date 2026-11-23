"""Esquemas HTTP de la lista de espera."""
from marshmallow import Schema, fields, validate

from app.core.presentation.campos_peru import CelularPeru

TIPOS_OCASION = ("familiar", "romantica", "reunion")


class InscribirInvitadoSchema(Schema):
    sede_id = fields.Int(required=True, validate=validate.Range(min=1))
    fecha = fields.Date(required=True)
    hora = fields.Time(required=True)
    num_personas = fields.Int(required=True, validate=validate.Range(min=1, max=30))
    tipo_ocasion = fields.Str(required=True, validate=validate.OneOf(TIPOS_OCASION))
    cliente_nombre = fields.Str(required=True, validate=validate.Length(min=2, max=100))
    cliente_contacto = CelularPeru(required=True)


class InscribirRegistradoSchema(InscribirInvitadoSchema):
    """Cliente con sesión: nombre y contacto son opcionales (se toman de su perfil)."""

    cliente_nombre = fields.Str(required=False, validate=validate.Length(min=2, max=100))
    cliente_contacto = CelularPeru(required=False)
