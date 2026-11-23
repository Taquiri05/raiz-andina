"""comprobante digital de pago: marca de envío por correo (HU-29, RF-PAG-05)

Revision ID: b8e2f4a6c013
Revises: a7d3e9b1c846
Create Date: 2026-11-08 00:00:00.000000

Cambio aditivo: una columna nullable, sin default y sin relleno de datos.
  pagos.comprobante_enviado_at   instante en que se envió el comprobante por correo; NULL = aún no enviado.
                                 La tarea de envío bloquea la fila del pago y no reenvía si ya está marcada.
pagos.comprobante_numero (VARCHAR(20), UNIQUE) ya existe: los pagos confirmados antes de este paso
reciben su número de forma perezosa cuando se pide el comprobante.
"""
from alembic import op
import sqlalchemy as sa


revision = "b8e2f4a6c013"
down_revision = "a7d3e9b1c846"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("pagos", sa.Column("comprobante_enviado_at", sa.DateTime(), nullable=True))


def downgrade():
    op.drop_column("pagos", "comprobante_enviado_at")
