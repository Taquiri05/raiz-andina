"""Ejecuta las migraciones versionadas en el destino privado de Raíz Andina."""
import os
import sys
from urllib.parse import urlsplit

from alembic.script import ScriptDirectory
from flask_migrate import upgrade
from sqlalchemy import text

from app import create_app
from app.extensions import db


def main():
    endpoint = os.environ["RAIZ_AWS_RDS_HOST"]
    url = urlsplit(os.environ["DATABASE_URL"])
    if (
        os.environ.get("DB_NAME_OVERRIDE")
        or os.environ.get("FLASK_ENV") != "production"
        or not endpoint.endswith(".us-east-2.rds.amazonaws.com")
        or (url.hostname, url.port, url.username, url.path)
        != (endpoint, 3306, "raiz_migrator", "/raiz_andina")
        or url.scheme != "mysql+pymysql"
    ):
        raise RuntimeError("Destino AWS inesperado.")

    directory = "/app/migrations"
    heads = ScriptDirectory(directory).get_heads()
    if len(heads) != 1:
        raise RuntimeError("Se esperaba una sola revisión final.")
    with create_app("production").app_context(), db.engine.connect() as connection:
        if connection.execute(text("SELECT DATABASE()")).scalar_one() != "raiz_andina":
            raise RuntimeError("Esquema AWS inesperado.")
        if not connection.execute(text("SHOW SESSION STATUS LIKE 'Ssl_cipher'")).one()[1]:
            raise RuntimeError("La conexión debe usar TLS.")
        if connection.execute(text("SELECT @@SESSION.foreign_key_checks")).scalar_one() != 1:
            raise RuntimeError("Las claves foráneas deben verificarse.")
        if connection.execute(text("SELECT GET_LOCK('raiz-andina-pc3-migration', 10)")).scalar() != 1:
            raise RuntimeError("Otra migración mantiene el bloqueo.")
        try:
            connection.commit()
            upgrade(directory=directory)
            versions = connection.execute(text("SELECT version_num FROM alembic_version")).scalars().all()
            if versions != heads:
                raise RuntimeError("La migración no alcanzó la revisión esperada.")
            print(f"Revisión Alembic: {heads[0]}", flush=True)
        finally:
            connection.execute(text("SELECT RELEASE_LOCK('raiz-andina-pc3-migration')"))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        original = getattr(exc, "orig", exc)
        code = original.args[0] if original.args and isinstance(original.args[0], int) else "-"
        print(f"Migración AWS fallida: {type(exc).__name__} ({code})", file=sys.stderr)
        sys.exit(1)
