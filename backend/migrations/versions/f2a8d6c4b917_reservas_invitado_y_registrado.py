"""reservas para invitado y cliente registrado (Clean 6.73)

Revision ID: f2a8d6c4b917
Revises: e4b7c1a9d305
Create Date: 2026-11-07 00:00:00.000000

Cambio aditivo: dos columnas nulas y un índice.
  reserva.usuario_id              cliente registrado dueño de la reserva; NULL = invitado o reserva anterior
  reserva.seguimiento_token_hash  SHA-256 del token que se entrega una sola vez al invitado
  ix_reserva_usuario_fecha        GET /api/reservas/mis-reservas
Las filas existentes quedan con ambas columnas en NULL y siguen cancelándose con su código.
"""
from alembic import op
import sqlalchemy as sa


revision = "f2a8d6c4b917"
down_revision = "e4b7c1a9d305"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("reserva", sa.Column("usuario_id", sa.Integer(), nullable=True))
    op.add_column("reserva", sa.Column("seguimiento_token_hash", sa.String(length=64), nullable=True))
    # El índice compuesto se crea antes que la FK: así MySQL no genera un índice implícito aparte.
    op.create_index("ix_reserva_usuario_fecha", "reserva", ["usuario_id", "fecha"], unique=False)
    op.create_foreign_key(
        "fk_reserva_usuario", "reserva", "usuarios", ["usuario_id"], ["id"], ondelete="RESTRICT"
    )


def downgrade():
    # Primero la FK: MySQL no deja soltar un índice que la respalda (error 1553).
    op.drop_constraint("fk_reserva_usuario", "reserva", type_="foreignkey")
    op.drop_index("ix_reserva_usuario_fecha", table_name="reserva")
    op.drop_column("reserva", "seguimiento_token_hash")
    op.drop_column("reserva", "usuario_id")
