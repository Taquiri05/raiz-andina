"""galería de fotos de portada por sede

Revision ID: e5b8c1a4d7f3
Revises: d4a7b9e1c3f2
Create Date: 2026-11-16 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "e5b8c1a4d7f3"
down_revision = "d4a7b9e1c3f2"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "sede_portadas",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sede_id", sa.Integer(), sa.ForeignKey("sedes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("url", sa.String(length=500), nullable=False),
        sa.Column("public_id", sa.String(length=200), nullable=True),
        sa.Column("orden", sa.SmallInteger(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_sede_portadas_sede_id", "sede_portadas", ["sede_id"])
    conexion = op.get_bind()
    # La portada única de cada sede pasa a ser la primera foto de su galería.
    conexion.execute(sa.text(
        "INSERT INTO sede_portadas (sede_id, url, public_id, orden, created_at) "
        "SELECT id, portada_url, portada_public_id, 1, CURRENT_TIMESTAMP FROM sedes WHERE portada_url IS NOT NULL"
    ))
    with op.batch_alter_table("sedes") as lote:
        lote.drop_column("portada_public_id")
        lote.drop_column("portada_url")


def downgrade():
    with op.batch_alter_table("sedes") as lote:
        lote.add_column(sa.Column("portada_url", sa.String(length=500), nullable=True))
        lote.add_column(sa.Column("portada_public_id", sa.String(length=200), nullable=True))
    conexion = op.get_bind()
    # Solo cabe una portada: la primera foto de cada sede (las demás se pierden).
    for sede_id, url, public_id in conexion.execute(sa.text(
        "SELECT p.sede_id, p.url, p.public_id FROM sede_portadas p "
        "WHERE p.orden = (SELECT MIN(q.orden) FROM sede_portadas q WHERE q.sede_id = p.sede_id)"
    )).fetchall():
        conexion.execute(
            sa.text("UPDATE sedes SET portada_url = :u, portada_public_id = :p WHERE id = :s"),
            {"u": url, "p": public_id, "s": sede_id},
        )
    op.drop_table("sede_portadas")  # el índice y la FK caen con la tabla (MySQL no deja borrar el índice de una FK)
