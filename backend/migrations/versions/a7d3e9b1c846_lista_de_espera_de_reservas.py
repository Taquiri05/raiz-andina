"""lista de espera de reservas (HU-38, RF-RES-05)

Revision ID: a7d3e9b1c846
Revises: f2a8d6c4b917
Create Date: 2026-11-08 00:00:00.000000

Cambio aditivo: una tabla nueva y su índice. No toca ninguna tabla existente.
  lista_espera.usuario_id   cliente registrado dueño; NULL = invitado
  lista_espera.token_hash   SHA-256 del token del invitado (se entrega una sola vez)
  ix_lista_espera_sede_fecha_estado   inscribir y procesar liberaciones por sede y fecha
Los parámetros lista_espera_ventana_min (15) y lista_espera_max_activas (3) se siembran con
seed.py, igual que los demás parámetros de reservas (no hay migración de datos).
"""
from alembic import op
import sqlalchemy as sa


revision = "a7d3e9b1c846"
down_revision = "f2a8d6c4b917"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "lista_espera",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("sede_id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=True),
        sa.Column("cliente_nombre", sa.String(length=100), nullable=True),
        sa.Column("cliente_contacto", sa.String(length=20), nullable=True),
        sa.Column("token_hash", sa.String(length=64), nullable=True),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("hora", sa.Time(), nullable=False),
        sa.Column("num_personas", sa.SmallInteger(), nullable=False),
        sa.Column(
            "tipo_ocasion",
            sa.Enum("familiar", "romantica", "reunion", name="tipo_ocasion_lista_espera"),
            nullable=False,
        ),
        sa.Column(
            "estado",
            sa.Enum(
                "ESPERANDO", "NOTIFICADO", "CONVERTIDA", "EXPIRADA", "CANCELADA",
                name="estado_lista_espera",
            ),
            server_default="ESPERANDO",
            nullable=False,
        ),
        sa.Column("notificado_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("num_personas > 0", name="ck_lista_espera_personas"),
        sa.CheckConstraint(
            "usuario_id IS NOT NULL OR (cliente_nombre IS NOT NULL AND cliente_contacto IS NOT NULL "
            "AND token_hash IS NOT NULL)",
            name="ck_lista_espera_identidad",
        ),
        sa.ForeignKeyConstraint(["sede_id"], ["sedes.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_lista_espera_sede_fecha_estado", "lista_espera", ["sede_id", "fecha", "estado"], unique=False
    )


def downgrade():
    # Quitar la tabla elimina también sus índices, claves foráneas y restricciones.
    op.drop_table("lista_espera")
