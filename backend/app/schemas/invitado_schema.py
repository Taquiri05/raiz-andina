"""Schema reutilizable para datos de invitado (RF-AUT-06, HU-04).

El cliente sin cuenta puede comprar dando solo sus datos de contacto (CA1).
Este schema no expone un endpoint propio — lo importa el módulo de Pedidos
al construir el schema de creación de pedido, para validar el bloque de
datos de invitado cuando el pedido no lleva JWT de cliente.
"""
from marshmallow import Schema, fields, validate

from app.core.presentation.campos_peru import CelularPeru


class InvitadoSchema(Schema):
    """Datos de contacto de un invitado, tal como se guardan en `pedidos`."""

    invitado_nombre = fields.Str(required=True, validate=validate.Length(min=2, max=100))
    invitado_telefono = CelularPeru(required=True)
    invitado_email = fields.Email(required=True, validate=validate.Length(max=120))
