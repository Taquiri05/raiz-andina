"""índice para conciliación de pagos pendientes

Revision ID: b3c8a0f9d642
Revises: a42e9c7d1f35
Create Date: 2026-11-03 00:00:00.000000

"""
from alembic import op


revision = "b3c8a0f9d642"
down_revision = "a42e9c7d1f35"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index("ix_pagos_estado_created_at", "pagos", ["estado", "created_at"], unique=False)


def downgrade():
    op.drop_index("ix_pagos_estado_created_at", table_name="pagos")
