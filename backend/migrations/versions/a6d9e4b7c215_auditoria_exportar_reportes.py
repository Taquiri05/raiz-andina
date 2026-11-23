"""auditoría de exportaciones del Paso 27

Revision ID: a6d9e4b7c215
Revises: f3b8d1e5a470
Create Date: 2026-11-11 00:00:00.000000

Agrega de forma aditiva ``EXPORTAR`` al ENUM ``accion_auditoria``. La
entidad ya es VARCHAR(50), por lo que ``reportes`` no necesita cambio de
esquema. Para que el downgrade sea reversible aun con exportaciones ya
registradas, elimina solo esas auditorías antes de volver al ENUM anterior;
la tabla continúa siendo de solo inserción durante el uso normal.

SQLite representa este Enum como texto, sin una restricción ENUM nativa. Por
eso allí no se altera la columna; sí se ejecuta la limpieza del downgrade.
"""
from alembic import op
import sqlalchemy as sa


revision = "a6d9e4b7c215"
down_revision = "f3b8d1e5a470"
branch_labels = None
depends_on = None

ACCIONES_ANTES = ("CREAR", "EDITAR", "ELIMINAR", "REEMBOLSAR", "CAMBIAR_ESTADO", "LOGIN")
ACCIONES_DESPUES = ACCIONES_ANTES + ("EXPORTAR",)
NOMBRE_ENUM = "accion_auditoria"


def _es_sqlite() -> bool:
    return op.get_bind().dialect.name == "sqlite"


def _cambiar_enum(antes, despues) -> None:
    """Altera el ENUM nativo de MySQL; SQLite almacena ya texto libre."""
    if _es_sqlite():
        return
    op.alter_column(
        "auditoria",
        "accion",
        existing_type=sa.Enum(*antes, name=NOMBRE_ENUM),
        type_=sa.Enum(*despues, name=NOMBRE_ENUM),
        existing_nullable=False,
    )


def upgrade():
    _cambiar_enum(ACCIONES_ANTES, ACCIONES_DESPUES)


def downgrade():
    # Reversibilidad explícita: una fila EXPORTAR no cabe en el ENUM anterior.
    # ``entidad`` es VARCHAR, pero se limpia también ``reportes`` por si una
    # inserción histórica hubiera usado otra acción para esa entidad.
    op.get_bind().execute(
        sa.text("DELETE FROM auditoria WHERE accion = 'EXPORTAR' OR entidad = 'reportes'")
    )
    _cambiar_enum(ACCIONES_DESPUES, ACCIONES_ANTES)
