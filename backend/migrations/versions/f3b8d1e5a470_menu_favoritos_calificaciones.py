"""menú incremento 26b: favoritos y calificaciones de platos (HU-15, HU-16)

Revision ID: f3b8d1e5a470
Revises: e1a7c4d9b362
Create Date: 2026-11-09 00:00:00.000000

Cambio aditivo: dos tablas nuevas, sin tocar ninguna tabla ni dato existente.
  favoritos       (usuario_id, producto_id) PK compuesta (un producto se marca una sola vez por usuario; marcar de
                  nuevo es idempotente) y created_at. FK a usuarios y a productos con ON DELETE CASCADE (un favorito
                  no tiene sentido sin su usuario o su producto).
  calificaciones  una calificación por usuario y producto: UNIQUE(usuario_id, producto_id) (el reenvío ACTUALIZA, no
                  duplica, ni siquiera con peticiones simultáneas: se resuelve con un upsert sobre este UNIQUE).
                  estrellas SMALLINT con CHECK 1 a 5 (MySQL 8 lo hace cumplir). created_at / updated_at (reloj de
                  Lima, hora de pared sin zona, como el resto del sistema). FK a usuarios y a productos con
                  ON DELETE RESTRICT (una opinión no se pierde en silencio). Índice por producto_id para el
                  promedio (GROUP BY) al armar la carta.
El promedio y el total se calculan desde `calificaciones` (fuente de verdad); las columnas ya existentes
`productos.calificacion_promedio` y `productos.calificacion_total` quedan SIN USO y no se modifican.
La regla «quién puede calificar» (pedido ENTREGADO con el producto, pago no reembolsado) la valida el servicio.
"""
from alembic import op
import sqlalchemy as sa


revision = "f3b8d1e5a470"
down_revision = "e1a7c4d9b362"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "favoritos",
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("producto_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("usuario_id", "producto_id"),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"], name="fk_favorito_usuario", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["producto_id"], ["productos.id"], name="fk_favorito_producto", ondelete="CASCADE"),
    )
    op.create_index("ix_favoritos_producto", "favoritos", ["producto_id"])

    op.create_table(
        "calificaciones",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("producto_id", sa.Integer(), nullable=False),
        sa.Column("estrellas", sa.SmallInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("usuario_id", "producto_id", name="uq_calificacion_usuario_producto"),
        sa.CheckConstraint("estrellas BETWEEN 1 AND 5", name="ck_calificacion_estrellas"),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"], name="fk_calificacion_usuario", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["producto_id"], ["productos.id"], name="fk_calificacion_producto", ondelete="RESTRICT"),
    )
    op.create_index("ix_calificaciones_producto", "calificaciones", ["producto_id"])


def downgrade():
    # Se borran las tablas completas: sus índices caen con ellas (MySQL no deja soltar a mano el índice que respalda una FK).
    op.drop_table("calificaciones")
    op.drop_table("favoritos")
