"""auditoria (Paso 16, RF-ADM-05, RN-16)

Tabla de solo inserción con el registro de acciones de ADMIN_SEDE y
SUPER_ADMIN (database.md §3.9). Sin soft-delete: nunca se edita ni se borra.

Revision ID: d7e2b5a1c903
Revises: c4a91d2e7b10
Create Date: 2026-09-30 18:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision = 'd7e2b5a1c903'
down_revision = 'c4a91d2e7b10'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'auditoria',
        sa.Column(
            'id',
            sa.BigInteger().with_variant(mysql.BIGINT(unsigned=True), 'mysql').with_variant(sa.Integer(), 'sqlite'),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column('usuario_id', sa.Integer(), nullable=False),
        sa.Column('sede_id', sa.Integer(), nullable=True),
        sa.Column(
            'accion',
            sa.Enum('CREAR', 'EDITAR', 'ELIMINAR', 'REEMBOLSAR', 'CAMBIAR_ESTADO', 'LOGIN',
                    name='accion_auditoria'),
            nullable=False,
        ),
        sa.Column('entidad', sa.String(length=50), nullable=False),
        sa.Column('entidad_id', sa.Integer().with_variant(mysql.INTEGER(unsigned=True), 'mysql'), nullable=True),
        sa.Column('datos_antes', sa.JSON(), nullable=True),
        sa.Column('datos_despues', sa.JSON(), nullable=True),
        sa.Column('ip', sa.String(length=45), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['sede_id'], ['sedes.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_auditoria_sede_created', 'auditoria', ['sede_id', 'created_at'])


def downgrade():
    op.drop_index('ix_auditoria_sede_created', table_name='auditoria')
    op.drop_table('auditoria')
