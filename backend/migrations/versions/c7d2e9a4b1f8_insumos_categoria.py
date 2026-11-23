"""insumos.categoria: categoría opcional del insumo (catálogo de insumos comunes)

Revision ID: c7d2e9a4b1f8
Revises: a1c4e7b9d2f6
Create Date: 2026-11-17 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "c7d2e9a4b1f8"
down_revision = "a1c4e7b9d2f6"
branch_labels = None
depends_on = None


def upgrade():
    # Aditiva y nullable: los insumos existentes quedan «Sin categoría».
    op.add_column("insumos", sa.Column("categoria", sa.String(length=40), nullable=True))


def downgrade():
    op.drop_column("insumos", "categoria")
