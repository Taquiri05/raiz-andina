"""movimientos_inventario.costo_unitario: costo por unidad opcional (kardex valorizado)

Revision ID: d4a9c1e7b3f2
Revises: c7d2e9a4b1f8
Create Date: 2026-11-17 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "d4a9c1e7b3f2"
down_revision = "c7d2e9a4b1f8"
branch_labels = None
depends_on = None


def upgrade():
    # Aditiva y nullable: los movimientos existentes quedan sin costo y el kardex muestra «—».
    op.add_column("movimientos_inventario", sa.Column("costo_unitario", sa.Numeric(precision=12, scale=4), nullable=True))


def downgrade():
    op.drop_column("movimientos_inventario", "costo_unitario")
