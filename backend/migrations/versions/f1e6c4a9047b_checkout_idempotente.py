"""Identidad de las operaciones de checkout recuperables."""
from alembic import op
import sqlalchemy as sa

revision = "f1e6c4a9047b"
down_revision = "d4a9c1e7b3f2"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("pedidos") as batch:
        batch.add_column(sa.Column("checkout_clave", sa.String(64), nullable=True))
        batch.add_column(sa.Column("checkout_huella", sa.String(64), nullable=True))
        batch.create_unique_constraint("uq_pedidos_checkout_clave", ["checkout_clave"])


def downgrade():
    with op.batch_alter_table("pedidos") as batch:
        batch.drop_constraint("uq_pedidos_checkout_clave", type_="unique")
        batch.drop_column("checkout_huella")
        batch.drop_column("checkout_clave")
