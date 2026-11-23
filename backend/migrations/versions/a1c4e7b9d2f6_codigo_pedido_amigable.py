"""código de pedido amigable (RAIZ-XXXXXX): amplía pedidos.codigo

Revision ID: a1c4e7b9d2f6
Revises: e5b8c1a4d7f3
Create Date: 2026-11-17 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "a1c4e7b9d2f6"
down_revision = "e5b8c1a4d7f3"
branch_labels = None
depends_on = None


def upgrade():
    # Aditiva: los pedidos viejos (RA-XXXXXXX) conservan su código; los nuevos usan RAIZ-XXXXXX (11 caracteres).
    with op.batch_alter_table("pedidos") as lote:
        lote.alter_column("codigo", existing_type=sa.CHAR(10), type_=sa.String(12), existing_nullable=False)


def downgrade():
    conexion = op.get_bind()
    largos = conexion.execute(sa.text("SELECT COUNT(*) FROM pedidos WHERE CHAR_LENGTH(codigo) > 10")).scalar()
    if largos:
        raise RuntimeError(
            f"No se puede volver a CHAR(10): hay {largos} pedido(s) con código RAIZ-XXXXXX. "
            "El downgrade no los recorta para no perder la clave de seguimiento."
        )
    with op.batch_alter_table("pedidos") as lote:
        lote.alter_column("codigo", existing_type=sa.String(12), type_=sa.CHAR(10), existing_nullable=False)
