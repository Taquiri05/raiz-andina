"""crear tablas de inventario del Paso 17

Revision ID: f6c8d2e4a901
Revises: b3c8a0f9d642
Create Date: 2026-11-04 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "f6c8d2e4a901"
down_revision = "b3c8a0f9d642"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "insumos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sede_id", sa.Integer(), sa.ForeignKey("sedes.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("nombre", sa.String(length=80), nullable=False),
        sa.Column("unidad", sa.Enum("KG", "G", "L", "ML", "UNIDAD", name="unidad_insumo"), nullable=False),
        sa.Column("stock_actual", sa.Numeric(10, 3), nullable=False, server_default="0"),
        sa.Column("stock_minimo", sa.Numeric(10, 3), nullable=False, server_default="0"),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("sede_id", "nombre", name="uq_insumo_sede_nombre"),
    )
    op.create_index("ix_insumos_sede_activo", "insumos", ["sede_id", "activo"])
    op.create_table(
        "recetas",
        sa.Column("producto_id", sa.Integer(), sa.ForeignKey("productos.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("insumo_id", sa.Integer(), sa.ForeignKey("insumos.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("cantidad", sa.Numeric(10, 3), nullable=False),
    )
    op.create_table(
        "movimientos_inventario",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("insumo_id", sa.Integer(), sa.ForeignKey("insumos.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("tipo", sa.Enum("ENTRADA", "SALIDA_VENTA", "AJUSTE", "REVERSION", name="tipo_movimiento_inventario"), nullable=False),
        sa.Column("cantidad", sa.Numeric(10, 3), nullable=False),
        sa.Column("stock_resultante", sa.Numeric(10, 3), nullable=False),
        sa.Column("pedido_id", sa.Integer(), sa.ForeignKey("pedidos.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("motivo", sa.String(length=200), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("insumo_id", "pedido_id", "tipo", name="uq_movimiento_inventario_pedido"),
    )
    op.create_index("ix_movimiento_inventario_insumo_created", "movimientos_inventario", ["insumo_id", "created_at"])
    op.create_table(
        "incidentes_inventario",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sede_id", sa.Integer(), sa.ForeignKey("sedes.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("pedido_id", sa.Integer(), sa.ForeignKey("pedidos.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("pago_id", sa.Integer(), sa.ForeignKey("pagos.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("estado", sa.Enum("PENDIENTE", "RESUELTO", name="estado_incidente_inventario"), nullable=False, server_default="PENDIENTE"),
        sa.Column("motivo", sa.String(length=200), nullable=False),
        sa.Column("detalles", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("resuelto_at", sa.DateTime(), nullable=True),
        sa.Column("resuelto_por", sa.Integer(), sa.ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=True),
        sa.UniqueConstraint("pago_id", name="uq_incidente_inventario_pago"),
    )
    op.create_index("ix_incidente_inventario_sede_estado", "incidentes_inventario", ["sede_id", "estado"])


def downgrade():
    op.drop_index("ix_incidente_inventario_sede_estado", table_name="incidentes_inventario")
    op.drop_table("incidentes_inventario")
    op.drop_index("ix_movimiento_inventario_insumo_created", table_name="movimientos_inventario")
    op.drop_table("movimientos_inventario")
    op.drop_table("recetas")
    op.drop_index("ix_insumos_sede_activo", table_name="insumos")
    op.drop_table("insumos")
