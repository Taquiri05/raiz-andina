"""índices de rendimiento respaldados por EXPLAIN (Clean 6.72)

Revision ID: e4b7c1a9d305
Revises: d8c3f5a1b7e9
Create Date: 2026-11-07 00:00:00.000000

Consultas que los usan (backend/app/modules):
  ix_pedidos_sede_created           historial/panel de pedidos por sede y fecha, dashboard
  ix_pedidos_usuario_created        GET /api/pedidos/mis-pedidos
  ix_pedidos_estado_pago_created    tarea de autocancelación (RN-03), cada 60 s
  ix_productos_sede_activo_cat      carta por sede, categoría y estado activo
No se agrega (sede_id, estado, pagado_at): el KDS ordena por COALESCE(pagado_at, enviado_cocina_at)
y el índice no evita el filesort (ver EXPLAIN en el reporte); se revisará en la prueba de carga.
"""
from alembic import op
import sqlalchemy as sa


revision = "e4b7c1a9d305"
down_revision = "d8c3f5a1b7e9"
branch_labels = None
depends_on = None

INDICES = (
    ("ix_pedidos_sede_created", "pedidos", ["sede_id", "created_at"]),
    ("ix_pedidos_usuario_created", "pedidos", ["usuario_id", "created_at"]),
    ("ix_pedidos_estado_pago_created", "pedidos", ["estado_pago", "created_at"]),
    ("ix_productos_sede_activo_cat", "productos", ["sede_id", "activo", "categoria_id"]),
)
# Columnas con clave foránea cuyo índice implícito MySQL puede reemplazar por uno compuesto.
COLUMNAS_FK = (("pedidos", "sede_id"), ("pedidos", "usuario_id"), ("productos", "sede_id"))


def _asegurar_indice_para_fk(tabla: str, columna: str, excluir: set[str]) -> None:
    """Evita el error 1553 de MySQL: la FK necesita un índice que empiece por su columna."""
    existentes = sa.inspect(op.get_bind()).get_indexes(tabla)
    cubierto = any(
        i["name"] not in excluir and i["column_names"] and i["column_names"][0] == columna
        for i in existentes
    )
    if not cubierto:
        op.create_index(columna, tabla, [columna])


def upgrade():
    for nombre, tabla, columnas in INDICES:
        op.create_index(nombre, tabla, columnas, unique=False)


def downgrade():
    nombres = {nombre for nombre, _, _ in INDICES}
    for tabla, columna in COLUMNAS_FK:
        _asegurar_indice_para_fk(tabla, columna, nombres)
    for nombre, tabla, _ in reversed(INDICES):
        op.drop_index(nombre, table_name=tabla)
