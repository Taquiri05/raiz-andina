"""token hash de seguimiento de pedidos invitados

Revision ID: e19a4f7c2d08
Revises: d7e2b5a1c903
Create Date: 2026-11-03 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = "e19a4f7c2d08"
down_revision = "d7e2b5a1c903"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("pedidos", sa.Column("seguimiento_token_hash", sa.String(length=64), nullable=True))


def downgrade():
    op.drop_column("pedidos", "seguimiento_token_hash")
