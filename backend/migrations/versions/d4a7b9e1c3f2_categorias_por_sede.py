"""categorías configurables por sede

Revision ID: d4a7b9e1c3f2
Revises: c7e2a9d4b6f1
Create Date: 2026-11-16 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "d4a7b9e1c3f2"
down_revision = "c7e2a9d4b6f1"
branch_labels = None
depends_on = None

NOMBRE_GENERICO = "Otros"


def _unique_sobre_nombre(conexion):
    for restriccion in sa.inspect(conexion).get_unique_constraints("categorias"):
        if restriccion["column_names"] == ["nombre"]:
            return restriccion["name"]
    return None


def upgrade():
    conexion = op.get_bind()
    nombre_unico = _unique_sobre_nombre(conexion)
    with op.batch_alter_table("categorias") as lote:
        lote.add_column(sa.Column("sede_id", sa.Integer(), nullable=True))
        lote.create_foreign_key("fk_categorias_sede", "sedes", ["sede_id"], ["id"], ondelete="RESTRICT")
        if nombre_unico:
            lote.drop_constraint(nombre_unico, type_="unique")
        lote.create_unique_constraint("uq_categoria_sede_nombre", ["sede_id", "nombre"])

    # Copia de las categorías globales a cada sede y reasignación de sus productos.
    globales = conexion.execute(sa.text(
        "SELECT id, nombre, descripcion, orden, activo FROM categorias WHERE sede_id IS NULL ORDER BY orden, id"
    )).fetchall()
    sedes = [fila[0] for fila in conexion.execute(sa.text("SELECT id FROM sedes ORDER BY id")).fetchall()]
    for sede_id in sedes:
        for g in globales:
            conexion.execute(
                sa.text(
                    "INSERT INTO categorias (sede_id, nombre, descripcion, orden, activo) "
                    "VALUES (:sede, :nombre, :descripcion, :orden, :activo)"
                ),
                {"sede": sede_id, "nombre": g.nombre, "descripcion": g.descripcion, "orden": g.orden, "activo": g.activo},
            )
            copia = conexion.execute(
                sa.text("SELECT id FROM categorias WHERE sede_id = :sede AND nombre = :nombre"),
                {"sede": sede_id, "nombre": g.nombre},
            ).scalar()
            conexion.execute(
                sa.text("UPDATE productos SET categoria_id = :copia WHERE sede_id = :sede AND categoria_id = :global"),
                {"copia": copia, "sede": sede_id, "global": g.id},
            )
    # Las globales quedan ocultas y sin productos (se conservan para poder volver atrás).
    conexion.execute(sa.text("UPDATE categorias SET activo = 0 WHERE sede_id IS NULL"))


def downgrade():
    conexion = op.get_bind()
    globales = {
        fila.nombre: fila.id
        for fila in conexion.execute(sa.text("SELECT id, nombre FROM categorias WHERE sede_id IS NULL")).fetchall()
    }
    copias = conexion.execute(sa.text("SELECT id, nombre FROM categorias WHERE sede_id IS NOT NULL")).fetchall()
    for copia in copias:
        destino = globales.get(copia.nombre)
        if destino is None:  # categoría propia de una sede: no existe a nivel global, va a «Otros»
            destino = globales.get(NOMBRE_GENERICO)
            if destino is None:
                conexion.execute(sa.text(
                    "INSERT INTO categorias (sede_id, nombre, descripcion, orden, activo) "
                    "VALUES (NULL, :n, NULL, 99, 1)"), {"n": NOMBRE_GENERICO})
                destino = conexion.execute(sa.text(
                    "SELECT id FROM categorias WHERE sede_id IS NULL AND nombre = :n"), {"n": NOMBRE_GENERICO}).scalar()
                globales[NOMBRE_GENERICO] = destino
        conexion.execute(sa.text("UPDATE productos SET categoria_id = :d WHERE categoria_id = :c"), {"d": destino, "c": copia.id})
    conexion.execute(sa.text("DELETE FROM categorias WHERE sede_id IS NOT NULL"))
    conexion.execute(sa.text("UPDATE categorias SET activo = 1 WHERE sede_id IS NULL"))
    with op.batch_alter_table("categorias") as lote:
        # Primero la clave foránea: MySQL no deja borrar el índice único del que depende.
        lote.drop_constraint("fk_categorias_sede", type_="foreignkey")
        lote.drop_constraint("uq_categoria_sede_nombre", type_="unique")
        lote.drop_column("sede_id")
        lote.create_unique_constraint("nombre", ["nombre"])
