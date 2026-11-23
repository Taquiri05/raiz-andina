"""Esquemas HTTP de Mesas y Reservas."""
from marshmallow import Schema, fields, validate

from app.core.presentation.campos_peru import CelularPeru
from app.modules.reservas.domain.reglas import CAPACIDAD_MAXIMA_MESA


TIPOS_OCASION = ("familiar", "romantica", "reunion")
ESTADOS_RESERVA = ("pendiente", "confirmada", "asistio", "completada", "cancelada")


class MesaCreateSchema(Schema):
    sede_id = fields.Int(required=False, validate=validate.Range(min=1))
    numero = fields.Int(required=True, validate=validate.Range(min=1, max=999))
    capacidad = fields.Int(required=True, validate=validate.Range(min=1, max=CAPACIDAD_MAXIMA_MESA))
    tipo_ocasion = fields.Str(required=True, validate=validate.OneOf(TIPOS_OCASION))


class MesaUpdateSchema(Schema):
    numero = fields.Int(validate=validate.Range(min=1, max=999))
    capacidad = fields.Int(validate=validate.Range(min=1, max=CAPACIDAD_MAXIMA_MESA))
    tipo_ocasion = fields.Str(validate=validate.OneOf(TIPOS_OCASION))


class MesaEstadoSchema(Schema):
    activo = fields.Bool(required=True)


class ReservaCreateSchema(Schema):
    sede_id = fields.Int(required=True, validate=validate.Range(min=1))
    cliente_nombre = fields.Str(required=True, validate=validate.Length(min=2, max=100))
    cliente_contacto = CelularPeru(required=True)
    fecha = fields.Date(required=True)
    hora = fields.Time(required=True)
    num_personas = fields.Int(required=True, validate=validate.Range(min=1, max=30))
    tipo_ocasion = fields.Str(required=True, validate=validate.OneOf(TIPOS_OCASION))


class ReservaCreateRegistradoSchema(ReservaCreateSchema):
    """Cliente con sesión: nombre y contacto son opcionales (se toman de su perfil)."""

    cliente_nombre = fields.Str(required=False, validate=validate.Length(min=2, max=100))
    cliente_contacto = CelularPeru(required=False)


class ReservaEstadoSchema(Schema):
    estado = fields.Str(required=True, validate=validate.OneOf(ESTADOS_RESERVA))


class ReservaCancelarSchema(Schema):
    codigo_confirmacion = fields.Str(required=True, validate=validate.Length(min=5, max=20))


class ReservaDisponibilidadSchema(Schema):
    sede_id = fields.Int(required=True, validate=validate.Range(min=1))
    fecha = fields.Date(required=True)
    hora = fields.Time(required=False, load_default=None)
    tipo_ocasion = fields.Str(required=True, validate=validate.OneOf(TIPOS_OCASION))
    num_personas = fields.Int(required=True, validate=validate.Range(min=1, max=30))
