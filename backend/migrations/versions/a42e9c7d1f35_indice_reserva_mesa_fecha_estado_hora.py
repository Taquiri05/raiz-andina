"""índice para bloqueo y búsqueda de reservas por mesa y fecha

Revision ID: a42e9c7d1f35
Revises: e19a4f7c2d08
Create Date: 2026-11-03 00:00:00.000000

"""
from alembic import op


revision = "a42e9c7d1f35"
down_revision = "e19a4f7c2d08"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(
        "ix_reserva_mesa_fecha_estado_hora",
        "reserva",
        ["mesa_id", "fecha", "estado", "hora"],
        unique=False,
    )


def downgrade():
    op.drop_index("ix_reserva_mesa_fecha_estado_hora", table_name="reserva")
