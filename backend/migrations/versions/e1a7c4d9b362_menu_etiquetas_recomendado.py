"""menú incremento 26a: etiquetas de producto y plato recomendado del día (HU-13, HU-14)

Revision ID: e1a7c4d9b362
Revises: c9d4a6e1f258
Create Date: 2026-11-09 00:00:00.000000

Cambio aditivo: dos tablas nuevas, sin tocar ninguna tabla ni dato existente.
  producto_etiquetas   (producto_id, etiqueta) PK compuesta; etiqueta ENUM('MAS_VENDIDO','NUEVO','PICANTE').
                       La PK ya impide repetir una etiqueta en un producto. FK a productos con ON DELETE CASCADE
                       (borrar un producto borra sus etiquetas). Índice por `etiqueta` para filtrar la carta.
  recomendaciones_dia  un recomendado por sede y día: UNIQUE(sede_id, fecha). FK a sedes y a productos
                       (ON DELETE RESTRICT). Que el producto sea de la misma sede lo valida el servicio.
`fecha` es la fecha de Lima del reloj único de la aplicación; el reemplazo del recomendado del día es un upsert
sobre el UNIQUE.
"""
from alembic import op
import sqlalchemy as sa


revision = "e1a7c4d9b362"
down_revision = "c9d4a6e1f258"
branch_labels = None
depends_on = None

ETIQUETAS = ("MAS_VENDIDO", "NUEVO", "PICANTE")


def upgrade():
    op.create_table(
        "producto_etiquetas",
        sa.Column("producto_id", sa.Integer(), nullable=False),
        sa.Column("etiqueta", sa.Enum(*ETIQUETAS, name="etiqueta_producto"), nullable=False),
        sa.PrimaryKeyConstraint("producto_id", "etiqueta"),
        sa.ForeignKeyConstraint(
            ["producto_id"], ["productos.id"], name="fk_producto_etiqueta_producto", ondelete="CASCADE"
        ),
    )
    op.create_index("ix_producto_etiquetas_etiqueta", "producto_etiquetas", ["etiqueta"])

    op.create_table(
        "recomendaciones_dia",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("sede_id", sa.Integer(), nullable=False),
        sa.Column("producto_id", sa.Integer(), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("sede_id", "fecha", name="uq_recomendacion_sede_fecha"),
        sa.ForeignKeyConstraint(["sede_id"], ["sedes.id"], name="fk_recomendacion_sede", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["producto_id"], ["productos.id"], name="fk_recomendacion_producto", ondelete="RESTRICT"
        ),
    )
    op.create_index("ix_recomendaciones_dia_producto", "recomendaciones_dia", ["producto_id"])


def downgrade():
    # Se borran las tablas completas: sus índices caen con ellas (MySQL no deja soltar a mano el índice que respalda una FK).
    op.drop_table("recomendaciones_dia")
    op.drop_table("producto_etiquetas")
