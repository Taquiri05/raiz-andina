"""fidelización: cuentas de puntos, movimientos, catálogo y cupones

Revision ID: d8c3f5a1b7e9
Revises: b5e8d2a7c4f1
Create Date: 2026-11-07 00:00:00.000000

Cambio aditivo: cuatro tablas nuevas y la FK de `pedidos.cupon_id` hacia
`cupones` (la columna ya existía, nula y sin FK). Ningún dato existente cambia.
"""
from alembic import context, op
import sqlalchemy as sa


revision = "d8c3f5a1b7e9"
down_revision = "b5e8d2a7c4f1"
branch_labels = None
depends_on = None

NIVELES = ("BRONCE", "PLATA", "ORO")


def _exigir_cero(sql: str, mensaje: str) -> None:
    if context.is_offline_mode():
        return
    cantidad = op.get_bind().execute(sa.text(sql)).scalar_one()
    if cantidad:
        raise RuntimeError(f"{mensaje} ({cantidad} filas).")


def upgrade():
    # La FK exige que no haya valores sueltos en pedidos.cupon_id.
    _exigir_cero(
        "SELECT COUNT(*) FROM pedidos WHERE cupon_id IS NOT NULL",
        "pedidos.cupon_id tiene valores sin cupón asociado",
    )

    op.create_table(
        "cuentas_fidelizacion",
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("saldo_puntos", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("puntos_12_meses", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("nivel", sa.Enum(*NIVELES, name="nivel_fidelizacion"), nullable=False, server_default="BRONCE"),
        sa.Column("nivel_actualizado_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("usuario_id"),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"], name="fk_fid_cuenta_usuario", ondelete="RESTRICT"),
        sa.CheckConstraint("saldo_puntos >= 0", name="ck_fid_saldo_no_negativo"),
        sa.CheckConstraint("puntos_12_meses >= 0", name="ck_fid_puntos_12m_no_negativo"),
    )

    op.create_table(
        "catalogo_cupones",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nombre", sa.String(length=80), nullable=False),
        sa.Column("puntos_requeridos", sa.Integer(), nullable=False),
        sa.Column("tipo_descuento", sa.Enum("MONTO", "PORCENTAJE", name="tipo_descuento_cupon"), nullable=False),
        sa.Column("valor", sa.Numeric(10, 2), nullable=False),
        sa.Column("monto_minimo_pedido", sa.Numeric(10, 2), nullable=False, server_default="0"),
        sa.Column("vigencia_dias", sa.SmallInteger(), nullable=False),
        sa.Column("nivel_minimo", sa.Enum(*NIVELES, name="nivel_minimo_cupon"), nullable=False, server_default="BRONCE"),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("puntos_requeridos > 0", name="ck_catalogo_puntos_positivos"),
        sa.CheckConstraint("valor > 0", name="ck_catalogo_valor_positivo"),
        sa.CheckConstraint("tipo_descuento <> 'PORCENTAJE' OR valor <= 100", name="ck_catalogo_porcentaje_maximo"),
        sa.CheckConstraint("vigencia_dias > 0", name="ck_catalogo_vigencia_positiva"),
    )

    op.create_table(
        "cupones",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("codigo", sa.CHAR(length=10), nullable=False),
        sa.Column("catalogo_id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("estado", sa.Enum("DISPONIBLE", "USADO", "VENCIDO", name="estado_cupon"), nullable=False, server_default="DISPONIBLE"),
        sa.Column("vence_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("codigo", name="uq_cupones_codigo"),
        sa.ForeignKeyConstraint(["catalogo_id"], ["catalogo_cupones.id"], name="fk_cupon_catalogo", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"], name="fk_cupon_usuario", ondelete="RESTRICT"),
    )
    op.create_index("ix_cupones_usuario_estado", "cupones", ["usuario_id", "estado"])

    op.create_table(
        "movimientos_puntos",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("tipo", sa.Enum("GANADO", "CANJEADO", "REVERTIDO", "AJUSTE", name="tipo_movimiento_puntos"), nullable=False),
        sa.Column("puntos", sa.Integer(), nullable=False),
        sa.Column("pedido_id", sa.Integer(), nullable=True),
        sa.Column("cupon_id", sa.Integer(), nullable=True),
        sa.Column("descripcion", sa.String(length=150), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"], name="fk_mov_puntos_usuario", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["pedido_id"], ["pedidos.id"], name="fk_mov_puntos_pedido", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["cupon_id"], ["cupones.id"], name="fk_mov_puntos_cupon", ondelete="RESTRICT"),
        # Un pedido no gana ni revierte puntos dos veces (RN-08, ESC-13).
        sa.UniqueConstraint("pedido_id", "tipo", name="uq_movimiento_puntos_pedido_tipo"),
    )
    op.create_index("ix_movimientos_puntos_usuario_creado", "movimientos_puntos", ["usuario_id", "created_at"])

    # La columna y su índice único (cupon_id) ya existían: solo se añade la FK.
    op.create_foreign_key("fk_pedido_cupon", "pedidos", "cupones", ["cupon_id"], ["id"], ondelete="RESTRICT")


def downgrade():
    _exigir_cero("SELECT COUNT(*) FROM movimientos_puntos", "Hay movimientos de puntos registrados")
    _exigir_cero("SELECT COUNT(*) FROM cupones", "Hay cupones emitidos")
    _exigir_cero("SELECT COUNT(*) FROM pedidos WHERE cupon_id IS NOT NULL", "Hay pedidos con cupón")

    # Primero la FK; el índice único `cupon_id` de pedidos permanece como estaba.
    op.drop_constraint("fk_pedido_cupon", "pedidos", type_="foreignkey")
    # drop_table elimina juntos índices y claves (evita el error 1553 de MySQL al
    # quitar a mano un índice que respalda una FK).
    op.drop_table("movimientos_puntos")
    op.drop_table("cupones")
    op.drop_table("catalogo_cupones")
    op.drop_table("cuentas_fidelizacion")
