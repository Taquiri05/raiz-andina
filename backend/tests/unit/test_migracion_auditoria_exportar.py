"""La revisión 20 mantiene su reversibilidad en el motor SQLite de pytest."""
import importlib.util
from pathlib import Path

import sqlalchemy as sa
from sqlalchemy.dialects import sqlite


def _migracion():
    ruta = Path(__file__).parents[2] / "migrations" / "versions" / "a6d9e4b7c215_auditoria_exportar_reportes.py"
    especificacion = importlib.util.spec_from_file_location("migracion_auditoria_exportar", ruta)
    modulo = importlib.util.module_from_spec(especificacion)
    assert especificacion.loader is not None
    especificacion.loader.exec_module(modulo)
    return modulo


class OperacionesSQLite:
    def __init__(self, conexion):
        self.conexion = conexion

    def get_bind(self):
        return self.conexion

    def alter_column(self, *_args, **_kwargs):  # pragma: no cover - la aserción es que no se llame
        raise AssertionError("SQLite no debe emitir ALTER COLUMN para un Enum que es VARCHAR")


def test_downgrade_sqlite_limpia_exportaciones_sin_alterar_varchar():
    motor = sa.create_engine("sqlite://")
    with motor.begin() as conexion:
        conexion.execute(sa.text("CREATE TABLE auditoria (accion VARCHAR(30), entidad VARCHAR(50))"))
        conexion.execute(sa.text("INSERT INTO auditoria VALUES ('EXPORTAR', 'reportes'), ('EDITAR', 'productos')"))
        migracion = _migracion()
        migracion.op = OperacionesSQLite(conexion)
        migracion.upgrade()
        migracion.downgrade()
        filas = conexion.execute(sa.text("SELECT accion, entidad FROM auditoria")).all()

    assert filas == [("EDITAR", "productos")]
    assert str(sa.Enum(*migracion.ACCIONES_DESPUES, name="accion_auditoria").compile(dialect=sqlite.dialect())).startswith("VARCHAR")
