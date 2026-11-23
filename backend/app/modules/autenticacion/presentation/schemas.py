"""Validación HTTP del módulo Autenticación."""
from marshmallow import Schema, ValidationError, fields, validate, validates

from app.core.presentation.campos_peru import CelularPeru

ROLES_VALIDOS = ["CLIENTE", "COCINA", "ADMIN_SEDE", "SUPER_ADMIN", "MOZO"]


class UsuarioSchema(Schema):
    id = fields.Int(dump_only=True)
    nombre = fields.Str(required=True)
    email = fields.Email(required=True)
    telefono = fields.Str(allow_none=True)
    rol = fields.Str(validate=validate.OneOf(ROLES_VALIDOS))
    sede_id = fields.Int(allow_none=True)
    activo = fields.Bool()
    created_at = fields.DateTime(dump_only=True)


class UsuarioCreateSchema(Schema):
    nombre = fields.Str(required=True, validate=validate.Length(min=2, max=100))
    email = fields.Email(required=True)
    telefono = CelularPeru(allow_none=True)
    password = fields.Str(required=True, validate=validate.Length(min=8, max=128))
    rol = fields.Str(required=True, validate=validate.OneOf(ROLES_VALIDOS))
    sede_id = fields.Int(allow_none=True)


class RegistroClienteSchema(Schema):
    nombre = fields.Str(required=True, validate=validate.Length(min=2, max=100))
    email = fields.Email(required=True)
    telefono = CelularPeru(allow_none=True)
    password = fields.Str(required=True, validate=validate.Length(min=8, max=128))


class UsuarioUpdateSchema(Schema):
    nombre = fields.Str(validate=validate.Length(min=2, max=100))
    email = fields.Email()
    telefono = CelularPeru(allow_none=True)
    rol = fields.Str(validate=validate.OneOf(ROLES_VALIDOS))
    sede_id = fields.Int(allow_none=True)
    confirmar_sin_admin = fields.Bool(load_default=False)


class CambiarSedeSchema(Schema):
    sede_id = fields.Int(required=True, strict=True)
    confirmar_sin_admin = fields.Bool(load_default=False)


class LoginSchema(Schema):
    email = fields.Email(required=True)
    password = fields.Str(required=True)


class CambiarPasswordSchema(Schema):
    password_actual = fields.Str(required=True)
    password_nueva = fields.Str(required=True, validate=validate.Length(min=8, max=128))

    @validates("password_nueva")
    def validar_password_nueva(self, value):
        if value == self.context.get("password_actual"):
            raise ValidationError("La nueva contraseña debe ser diferente a la actual.")


class RecuperarPasswordSchema(Schema):
    email = fields.Email(required=True)


class RestablecerPasswordSchema(Schema):
    token = fields.Str(required=True, validate=validate.Length(min=1, max=200))
    nueva_password = fields.Str(required=True, data_key="nueva_contraseña", validate=validate.Length(min=8, max=128))
