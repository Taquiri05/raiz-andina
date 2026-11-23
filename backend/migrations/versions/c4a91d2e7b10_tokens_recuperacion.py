"""tokens_recuperacion (Paso 15, RF-AUT-07)

Tabla de tokens de un solo uso para restablecer contraseña (database.md
§3.2). Solo se guarda el SHA-256 del token; el valor en texto plano viaja
únicamente en el correo.

Revision ID: c4a91d2e7b10
Revises: 22875ac4ae73
Create Date: 2026-09-30 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'c4a91d2e7b10'
down_revision = '22875ac4ae73'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'tokens_recuperacion',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('usuario_id', sa.Integer(), nullable=False),
        sa.Column('token_hash', sa.CHAR(length=64), nullable=False),
        sa.Column('expira_at', sa.DateTime(), nullable=False),
        sa.Column('usado_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('token_hash'),
    )


def downgrade():
    op.drop_table('tokens_recuperacion')
