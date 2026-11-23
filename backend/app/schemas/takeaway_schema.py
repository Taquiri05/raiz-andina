"""Schemas Marshmallow para el módulo takeaway / Pedidos (RF-PED-01 a 07)."""
from marshmallow import EXCLUDE, Schema, ValidationError, fields, validate, validates_schema

from app.core.presentation.campos_peru import CelularPeru


ESTADOS_PEDIDO = ("RECIBIDO", "EN_PREPARACION", "LISTO", "ENTREGADO", "CANCELADO")
MODALIDADES_PEDIDO = ("DELIVERY", "RECOJO")


class ItemPedidoSchema(Schema):
    """Schema para un ítem del pedido takeaway (flujo heredado)."""

    platillo_id = fields.Int(required=True)
    cantidad = fields.Int(required=True, validate=validate.Range(min=1, max=99))


class TakeawayCreateSchema(Schema):
    """Schema para creación de pedido takeaway (flujo heredado)."""

    cliente_nombre = fields.Str(required=True, validate=validate.Length(min=2, max=100))
    cliente_contacto = CelularPeru(required=True)
    items = fields.List(
        fields.Nested(ItemPedidoSchema),
        required=True,
        validate=validate.Length(min=1),
    )


class TakeawayEstadoSchema(Schema):
    """Schema para actualización de estado del pedido (también usado por RF-PED-04)."""

    estado = fields.Str(required=True, validate=validate.OneOf(ESTADOS_PEDIDO))


class ItemPedidoCreateSchema(Schema):
    """Schema para un ítem del carrito al confirmar el pedido (RF-PED-01)."""

    producto_id = fields.Int(required=True)
    cantidad = fields.Int(required=True, validate=validate.Range(min=1, max=99))
    nota = fields.Str(allow_none=True, validate=validate.Length(max=150))


class PedidoCreateSchema(Schema):
    """
    Schema para POST /api/pedidos (RF-PED-01 a 03). `unknown = EXCLUDE`
    porque el mismo body puede traer los campos de invitado
    (`invitado_nombre`/`telefono`/`email`, RF-AUT-06), validados aparte por
    `InvitadoSchema` en la ruta.
    """

    class Meta:
        unknown = EXCLUDE

    sede_id = fields.Int(required=True)
    modalidad = fields.Str(required=True, validate=validate.OneOf(MODALIDADES_PEDIDO))
    # HU-42: cupón de Fidelización, solo para clientes con sesión (se verifica al crear).
    cupon_codigo = fields.Str(allow_none=True, validate=validate.Length(max=20))
    direccion_entrega = fields.Str(allow_none=True, validate=validate.Length(max=250))
    referencia = fields.Str(allow_none=True, validate=validate.Length(max=200))
    notas = fields.Str(allow_none=True, validate=validate.Length(max=300))
    items = fields.List(
        fields.Nested(ItemPedidoCreateSchema),
        required=True,
        validate=validate.Length(min=1),
    )

    @validates_schema
    def _validar_direccion_si_delivery(self, datos, **kwargs):
        """RF-PED-02 / HU-19 CA1: delivery exige dirección de entrega."""
        if datos.get("modalidad") == "DELIVERY" and not datos.get("direccion_entrega"):
            raise ValidationError(
                "direccion_entrega es obligatoria para pedidos DELIVERY.",
                field_name="direccion_entrega",
            )
