"""pago tardío y reintento de reembolso (V18)

Revision ID: c9d4a6e1f258
Revises: b8e2f4a6c013
Create Date: 2026-11-09 00:00:00.000000

Cambio aditivo: dos columnas en `pagos`, sin relleno de datos.
  pagos.reembolso_intentos        intentos del job de reintento de reembolso de un pago tardío; el job se detiene
                                  al llegar a REEMBOLSO_REINTENTOS_MAX. NOT NULL DEFAULT 0 (las filas existentes
                                  quedan en 0).
  pagos.por_devolver_alertado_at  instante en que se avisó UNA sola vez al administrador de que el pago está
                                  «por devolver» (cobrado sobre un pedido cancelado sin devolución automática);
                                  NULL = aún no avisado.
Se guardan en la base (no en Redis) para que sobrevivan a reinicios y para no depender de un Redis que no existe en
desarrollo.
"""
from alembic import op
import sqlalchemy as sa


revision = "c9d4a6e1f258"
down_revision = "b8e2f4a6c013"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "pagos",
        sa.Column("reembolso_intentos", sa.SmallInteger(), nullable=False, server_default="0"),
    )
    op.add_column("pagos", sa.Column("por_devolver_alertado_at", sa.DateTime(), nullable=True))


def downgrade():
    op.drop_column("pagos", "por_devolver_alertado_at")
    op.drop_column("pagos", "reembolso_intentos")
