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


def _inspector():
    return None if context.is_offline_mode() else sa.inspect(op.get_bind())


def _preparar_sede(tabla, fk, backfill):
    inspector = _inspector()
    columna = None
    existente = None
    if inspector is not None:
        columna = next(
            (item for item in inspector.get_columns(tabla) if item["name"] == "sede_id"),
            None,
        )
        for relacion in inspector.get_foreign_keys(tabla):
            if relacion["name"] != fk and "sede_id" not in relacion["constrained_columns"]:
                continue
            if (
                relacion["name"] != fk
                or relacion["constrained_columns"] != ["sede_id"]
                or relacion["referred_table"] != "sedes"
                or relacion["referred_columns"] != ["id"]
                or (relacion.get("options") or {}).get("ondelete", "RESTRICT") not in (
                    "RESTRICT", "NO ACTION",
                )
            ):
                raise RuntimeError(f"Clave foránea inesperada para {tabla}.sede_id.")
            existente = relacion

    if columna is None:
        op.add_column(tabla, sa.Column("sede_id", sa.Integer(), nullable=True))

    if columna is None or columna["nullable"]:
        op.execute(backfill)
        _verificar_sin_nulos(tabla)
        # MySQL 8.4 rechaza cambiar la nulabilidad con la FK activa (error 1832).
        # La revisión original puede haber dejado esa FK y la columna nullable.
        if existente is not None:
            op.drop_constraint(fk, tabla, type_="foreignkey")
            existente = None
        op.alter_column(tabla, "sede_id", existing_type=sa.Integer(), nullable=False)

    if existente is None:
        op.create_foreign_key(
            fk, tabla, "sedes", ["sede_id"], ["id"], ondelete="RESTRICT"
        )


def _crear_indice(tabla, nombre, columnas, unique=False):
    inspector = _inspector()
    if inspector is not None:
        for indice in inspector.get_indexes(tabla):
            if indice["name"] == nombre:
                if indice["column_names"] != columnas or bool(indice["unique"]) != unique:
                    raise RuntimeError(f"Índice inesperado: {tabla}.{nombre}.")
                return
    op.create_index(nombre, tabla, columnas, unique=unique)


def upgrade():
    _preparar_sede(
        "mesa",
        "fk_mesa_sede",
        sa.text("UPDATE mesa SET sede_id = :sede_id WHERE sede_id IS NULL")
        .bindparams(sede_id=SEDE_LEGADA_ID),
    )

    # La nueva restricción debe estar activa antes de retirar la anterior.
    _crear_indice("mesa", "uq_mesa_sede_numero", ["sede_id", "numero"], unique=True)
    inspector = _inspector()
    if inspector is None or any(
        indice["name"] == "numero" for indice in inspector.get_indexes("mesa")
    ):
        op.drop_index("numero", table_name="mesa")
    _crear_indice(
        "mesa", "ix_mesa_sede_activo_tipo_capacidad",
        ["sede_id", "activo", "tipo_ocasion", "capacidad"],
    )

    _preparar_sede(
        "reserva",
        "fk_reserva_sede",
        "UPDATE reserva r JOIN mesa m ON m.id = r.mesa_id "
        "SET r.sede_id = m.sede_id WHERE r.sede_id IS NULL",
    )
    _crear_indice("reserva", "ix_reserva_sede_fecha_estado", ["sede_id", "fecha", "estado"])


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

    op.drop_constraint("fk_reserva_sede", "reserva", type_="foreignkey")
    op.drop_index("ix_reserva_sede_fecha_estado", table_name="reserva")
    op.drop_column("reserva", "sede_id")

    op.drop_constraint("fk_mesa_sede", "mesa", type_="foreignkey")
    op.drop_index("ix_mesa_sede_activo_tipo_capacidad", table_name="mesa")
    op.drop_index("uq_mesa_sede_numero", table_name="mesa")
    op.create_index("numero", "mesa", ["numero"], unique=True)
    op.drop_column("mesa", "sede_id")
