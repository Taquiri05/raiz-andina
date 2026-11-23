"""aislar mesas y reservas por sede

Revision ID: c9d4e1f7a6b2
Revises: f6c8d2e4a901
Create Date: 2026-11-06 00:00:00.000000
"""
from alembic import context, op
import sqlalchemy as sa


revision = "c9d4e1f7a6b2"
down_revision = "f6c8d2e4a901"
branch_labels = None
depends_on = None


# La base de desarrollo se verificó sin filas en mesa/reserva. El valor hace
# explícita la asignación histórica si una instalación anterior sí las tuviera;
# nunca se usa al crear una reserva pública nueva.
SEDE_LEGADA_ID = 1


def _verificar_sin_nulos(tabla: str) -> None:
    if context.is_offline_mode():
        return
    conexion = op.get_bind()
    faltantes = conexion.execute(
        sa.text(f"SELECT COUNT(*) FROM {tabla} WHERE sede_id IS NULL")
    ).scalar_one()
    if faltantes:
        raise RuntimeError(f"La migración dejó {faltantes} filas sin sede en {tabla}.")


def upgrade():
    op.add_column("mesa", sa.Column("sede_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_mesa_sede", "mesa", "sedes", ["sede_id"], ["id"], ondelete="RESTRICT"
    )

    # Backfill de mesas antes de reservas. En raiz_andina_dev no afecta filas
    # porque ambas tablas están vacías; en una instalación heredada usa la sede
    # histórica declarada, en vez de inventarla durante los requests públicos.
    op.execute(
        sa.text(
            "UPDATE mesa SET sede_id = :sede_id WHERE sede_id IS NULL"
        ).bindparams(sede_id=SEDE_LEGADA_ID)
    )
    _verificar_sin_nulos("mesa")
    op.alter_column("mesa", "sede_id", existing_type=sa.Integer(), nullable=False)

    # El número deja de ser global y pasa a ser único dentro de una sede.
    op.drop_index("numero", table_name="mesa")
    op.create_index("uq_mesa_sede_numero", "mesa", ["sede_id", "numero"], unique=True)
    op.create_index(
        "ix_mesa_sede_activo_tipo_capacidad",
        "mesa",
        ["sede_id", "activo", "tipo_ocasion", "capacidad"],
        unique=False,
    )

    op.add_column("reserva", sa.Column("sede_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_reserva_sede",
        "reserva",
        "sedes",
        ["sede_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.execute(
        "UPDATE reserva r JOIN mesa m ON m.id = r.mesa_id "
        "SET r.sede_id = m.sede_id WHERE r.sede_id IS NULL"
    )
    _verificar_sin_nulos("reserva")
    op.alter_column("reserva", "sede_id", existing_type=sa.Integer(), nullable=False)
    op.create_index(
        "ix_reserva_sede_fecha_estado",
        "reserva",
        ["sede_id", "fecha", "estado"],
        unique=False,
    )


def downgrade():
    if not context.is_offline_mode():
        conexion = op.get_bind()
        duplicados = conexion.execute(
            sa.text(
                "SELECT COUNT(*) FROM ("
                "SELECT numero FROM mesa GROUP BY numero HAVING COUNT(*) > 1"
                ") AS numeros_duplicados"
            )
        ).scalar_one()
        if duplicados:
            raise RuntimeError(
                "No se puede restaurar el UNIQUE global de mesa.numero: "
                "existen números repetidos entre sedes."
            )

    op.drop_index("ix_reserva_sede_fecha_estado", table_name="reserva")
    op.alter_column("reserva", "sede_id", existing_type=sa.Integer(), nullable=True)
    op.drop_constraint("fk_reserva_sede", "reserva", type_="foreignkey")
    op.drop_column("reserva", "sede_id")

    op.drop_index("ix_mesa_sede_activo_tipo_capacidad", table_name="mesa")
    op.drop_index("uq_mesa_sede_numero", table_name="mesa")
    op.create_index("numero", "mesa", ["numero"], unique=True)
    op.alter_column("mesa", "sede_id", existing_type=sa.Integer(), nullable=True)
    op.drop_constraint("fk_mesa_sede", "mesa", type_="foreignkey")
    op.drop_column("mesa", "sede_id")
