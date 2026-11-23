"""portada de la sede (imagen subida por el administrador de sede)

Revision ID: c7e2a9d4b6f1
Revises: a6d9e4b7c215
Create Date: 2026-11-15 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "c7e2a9d4b6f1"
down_revision = "a6d9e4b7c215"
branch_labels = None
depends_on = None


def upgrade():
    # Aditiva: dos columnas nulas; las sedes existentes quedan sin portada (la carta usa el fondo de cerros).
    op.add_column("sedes", sa.Column("portada_url", sa.String(length=500), nullable=True))
    op.add_column("sedes", sa.Column("portada_public_id", sa.String(length=200), nullable=True))


def downgrade():
    op.drop_column("sedes", "portada_public_id")
    op.drop_column("sedes", "portada_url")
