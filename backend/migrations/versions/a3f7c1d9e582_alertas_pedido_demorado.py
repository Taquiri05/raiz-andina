"""alertas de pedido demorado (una por pedido y estado)

Revision ID: a3f7c1d9e582
Revises: c9d4e1f7a6b2
Create Date: 2026-11-06 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "a3f7c1d9e582"
down_revision = "c9d4e1f7a6b2"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "pedido_alertas_demora",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("pedido_id", sa.Integer(), nullable=False),
        sa.Column("sede_id", sa.Integer(), nullable=False),
        sa.Column("estado", sa.String(length=20), nullable=False),
        sa.Column("umbral_min", sa.SmallInteger(), nullable=False),
        sa.Column("alertado_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["pedido_id"], ["pedidos.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["sede_id"], ["sedes.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("pedido_id", "estado", name="uq_alerta_demora_pedido_estado"),
    )
    op.create_index(
        "ix_alerta_demora_sede_alertado",
        "pedido_alertas_demora",
        ["sede_id", "alertado_at"],
        unique=False,
    )


def downgrade():
    # MySQL no permite quitar el índice que respalda la FK de sede_id; al
    # eliminar la tabla caen juntos índices y claves.
    op.drop_table("pedido_alertas_demora")
