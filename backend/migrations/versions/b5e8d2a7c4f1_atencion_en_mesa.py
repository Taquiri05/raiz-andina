"""atención en mesa: rol MOZO, cuentas, pedidos EN_MESA y cobro presencial

Revision ID: b5e8d2a7c4f1
Revises: a3f7c1d9e582
Create Date: 2026-11-07 00:00:00.000000

Cambio aditivo (ADR-13): valores nuevos de ENUM, columnas nulas y la tabla
`cuentas`. Ningún pedido, pago o reserva existente cambia de valor.
"""
from alembic import context, op
import sqlalchemy as sa


revision = "b5e8d2a7c4f1"
down_revision = "a3f7c1d9e582"
branch_labels = None
depends_on = None

ROLES_ANTES = ("CLIENTE", "COCINA", "ADMIN_SEDE", "SUPER_ADMIN")
ROLES_DESPUES = ROLES_ANTES + ("MOZO",)
MODALIDAD_ANTES = ("DELIVERY", "RECOJO")
MODALIDAD_DESPUES = MODALIDAD_ANTES + ("EN_MESA",)
METODO_ANTES = ("TARJETA", "YAPE", "PAGOEFECTIVO")
METODO_DESPUES = METODO_ANTES + ("EFECTIVO",)
RESERVA_ANTES = ("pendiente", "confirmada", "completada", "cancelada")
RESERVA_DESPUES = ("pendiente", "confirmada", "asistio", "completada", "cancelada")

CONDICION_ROL_SEDE = (
    "(rol IN ('COCINA', 'ADMIN_SEDE', 'MOZO') AND sede_id IS NOT NULL) "
    "OR (rol IN ('CLIENTE', 'SUPER_ADMIN') AND sede_id IS NULL)"
)


def _escalar(sql: str) -> int:
    return op.get_bind().execute(sa.text(sql)).scalar_one()


def _exigir_cero(sql: str, mensaje: str) -> None:
    if context.is_offline_mode():
        return
    cantidad = _escalar(sql)
    if cantidad:
        raise RuntimeError(f"{mensaje} ({cantidad} filas).")


def _cambiar_enum(tabla, columna, antes, despues, nullable=False, server_default=None):
    op.alter_column(
        tabla,
        columna,
        existing_type=sa.Enum(*antes),
        type_=sa.Enum(*despues),
        existing_nullable=nullable,
        existing_server_default=server_default,
    )


def upgrade():
    # --- usuarios: rol MOZO y regla rol <-> sede --------------------------------
    _exigir_cero(
        f"SELECT COUNT(*) FROM usuarios WHERE NOT ({CONDICION_ROL_SEDE})",
        "Hay usuarios que violarían ck_usuario_sede_por_rol",
    )
    _cambiar_enum("usuarios", "rol", ROLES_ANTES, ROLES_DESPUES)
    op.create_check_constraint("ck_usuario_sede_por_rol", "usuarios", CONDICION_ROL_SEDE)

    # --- mesa: estado mostrado al Mozo ------------------------------------------
    op.add_column(
        "mesa",
        sa.Column(
            "estado",
            sa.Enum("LIBRE", "RESERVADA", "OCUPADA", name="estado_mesa"),
            nullable=False,
            server_default="LIBRE",
        ),
    )

    # --- reserva: estado asistio (HU-39) ----------------------------------------
    _cambiar_enum("reserva", "estado", RESERVA_ANTES, RESERVA_DESPUES)

    # --- cuentas ----------------------------------------------------------------
    op.create_table(
        "cuentas",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("sede_id", sa.Integer(), nullable=False),
        sa.Column("mesa_id", sa.Integer(), nullable=False),
        sa.Column("mozo_id", sa.Integer(), nullable=False),
        sa.Column("reserva_id", sa.Integer(), nullable=True),
        sa.Column(
            "estado",
            sa.Enum("ABIERTA", "CERRADA", name="estado_cuenta"),
            nullable=False,
            server_default="ABIERTA",
        ),
        sa.Column("total", sa.Numeric(10, 2), nullable=False, server_default="0"),
        sa.Column("abierta_at", sa.DateTime(), nullable=False),
        sa.Column("cerrada_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["sede_id"], ["sedes.id"], name="fk_cuenta_sede", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["mesa_id"], ["mesa.id"], name="fk_cuenta_mesa", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["mozo_id"], ["usuarios.id"], name="fk_cuenta_mozo", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reserva_id"], ["reserva.id"], name="fk_cuenta_reserva", ondelete="RESTRICT"),
        sa.CheckConstraint(
            "estado <> 'CERRADA' OR cerrada_at IS NOT NULL", name="ck_cuenta_cerrada_con_fecha"
        ),
    )
    op.create_index("ix_cuentas_sede_estado", "cuentas", ["sede_id", "estado"])
    op.create_index("ix_cuentas_mozo_estado", "cuentas", ["mozo_id", "estado"])
    # Índice funcional: MySQL >= 8.0.13. Solo las cuentas ABIERTAS aportan valor.
    op.execute(
        "CREATE UNIQUE INDEX uq_cuenta_abierta_por_mesa ON cuentas "
        "((CASE WHEN estado = 'ABIERTA' THEN mesa_id END))"
    )

    # --- pedidos: modalidad EN_MESA ----------------------------------------------
    _cambiar_enum("pedidos", "modalidad", MODALIDAD_ANTES, MODALIDAD_DESPUES)
    op.add_column("pedidos", sa.Column("mesa_id", sa.Integer(), nullable=True))
    op.add_column("pedidos", sa.Column("mozo_id", sa.Integer(), nullable=True))
    op.add_column("pedidos", sa.Column("cuenta_id", sa.Integer(), nullable=True))
    op.add_column("pedidos", sa.Column("enviado_cocina_at", sa.DateTime(), nullable=True))
    op.create_foreign_key("fk_pedido_mesa", "pedidos", "mesa", ["mesa_id"], ["id"], ondelete="RESTRICT")
    op.create_foreign_key("fk_pedido_mozo", "pedidos", "usuarios", ["mozo_id"], ["id"], ondelete="RESTRICT")
    op.create_foreign_key("fk_pedido_cuenta", "pedidos", "cuentas", ["cuenta_id"], ["id"], ondelete="RESTRICT")
    op.create_index(
        "ix_pedidos_sede_modalidad_enviado", "pedidos", ["sede_id", "modalidad", "enviado_cocina_at"]
    )
    op.create_index("ix_pedidos_cuenta", "pedidos", ["cuenta_id"])
    op.create_check_constraint(
        "ck_pedido_mesa_segun_modalidad", "pedidos", "(modalidad = 'EN_MESA') = (mesa_id IS NOT NULL)"
    )
    op.create_check_constraint(
        "ck_pedido_mesa_sin_delivery", "pedidos", "modalidad <> 'EN_MESA' OR costo_delivery = 0"
    )

    # --- pagos: canal presencial --------------------------------------------------
    _cambiar_enum("pagos", "metodo", METODO_ANTES, METODO_DESPUES)
    op.add_column(
        "pagos",
        sa.Column(
            "canal",
            sa.Enum("ONLINE", "PRESENCIAL", name="canal_pago"),
            nullable=False,
            server_default="ONLINE",
        ),
    )
    op.add_column("pagos", sa.Column("cuenta_id", sa.Integer(), nullable=True))
    op.create_foreign_key("fk_pago_cuenta", "pagos", "cuentas", ["cuenta_id"], ["id"], ondelete="RESTRICT")
    op.create_index("ix_pagos_cuenta", "pagos", ["cuenta_id"])
    op.create_check_constraint(
        "ck_pago_presencial_con_cuenta",
        "pagos",
        "canal <> 'PRESENCIAL' OR (cuenta_id IS NOT NULL AND mp_payment_id IS NULL)",
    )


def downgrade():
    _exigir_cero("SELECT COUNT(*) FROM usuarios WHERE rol = 'MOZO'", "Hay cuentas MOZO; elimínelas antes")
    _exigir_cero("SELECT COUNT(*) FROM pedidos WHERE modalidad = 'EN_MESA'", "Hay pedidos EN_MESA")
    _exigir_cero("SELECT COUNT(*) FROM pagos WHERE canal = 'PRESENCIAL' OR metodo = 'EFECTIVO'", "Hay pagos presenciales")
    _exigir_cero("SELECT COUNT(*) FROM reserva WHERE estado = 'asistio'", "Hay reservas en estado asistio")
    _exigir_cero("SELECT COUNT(*) FROM cuentas", "Hay cuentas registradas")

    op.drop_constraint("ck_pago_presencial_con_cuenta", "pagos", type_="check")
    op.drop_constraint("fk_pago_cuenta", "pagos", type_="foreignkey")
    op.drop_index("ix_pagos_cuenta", table_name="pagos")
    op.drop_column("pagos", "cuenta_id")
    op.drop_column("pagos", "canal")
    _cambiar_enum("pagos", "metodo", METODO_DESPUES, METODO_ANTES)

    op.drop_constraint("ck_pedido_mesa_sin_delivery", "pedidos", type_="check")
    op.drop_constraint("ck_pedido_mesa_segun_modalidad", "pedidos", type_="check")
    op.drop_constraint("fk_pedido_cuenta", "pedidos", type_="foreignkey")
    op.drop_constraint("fk_pedido_mozo", "pedidos", type_="foreignkey")
    op.drop_constraint("fk_pedido_mesa", "pedidos", type_="foreignkey")
    op.drop_index("ix_pedidos_cuenta", table_name="pedidos")
    # Al crear el índice compuesto MySQL retiró el índice implícito de la FK sede_id;
    # se repone antes de quitar el compuesto, o la FK quedaría sin índice.
    if context.is_offline_mode() or "sede_id" not in {
        indice["name"] for indice in sa.inspect(op.get_bind()).get_indexes("pedidos")
    }:
        op.create_index("sede_id", "pedidos", ["sede_id"])
    op.drop_index("ix_pedidos_sede_modalidad_enviado", table_name="pedidos")
    op.drop_column("pedidos", "enviado_cocina_at")
    op.drop_column("pedidos", "cuenta_id")
    op.drop_column("pedidos", "mozo_id")
    op.drop_column("pedidos", "mesa_id")
    _cambiar_enum("pedidos", "modalidad", MODALIDAD_DESPUES, MODALIDAD_ANTES)

    op.drop_table("cuentas")

    _cambiar_enum("reserva", "estado", RESERVA_DESPUES, RESERVA_ANTES)
    op.drop_column("mesa", "estado")

    op.drop_constraint("ck_usuario_sede_por_rol", "usuarios", type_="check")
    _cambiar_enum("usuarios", "rol", ROLES_DESPUES, ROLES_ANTES)
