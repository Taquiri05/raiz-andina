"""Esquemas HTTP de Sedes."""
from marshmallow import Schema, fields, validate

from app.core.presentation.campos_peru import TelefonoSedePeru


class SedeCreateSchema(Schema):
    nombre = fields.Str(required=True, validate=validate.Length(min=2, max=80))
    direccion = fields.Str(required=True, validate=validate.Length(min=2, max=200))
    telefono = TelefonoSedePeru(allow_none=True)
    hora_apertura = fields.Time(required=True)
    hora_cierre = fields.Time(required=True)


class SedeUpdateSchema(Schema):
    nombre = fields.Str(validate=validate.Length(min=2, max=80))
    direccion = fields.Str(validate=validate.Length(min=2, max=200))
    telefono = TelefonoSedePeru(allow_none=True)
    hora_apertura = fields.Time()
    hora_cierre = fields.Time()


class SedeEstadoSchema(Schema):
    activa = fields.Bool(required=True)
