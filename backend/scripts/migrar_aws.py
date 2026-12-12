"""Inspecciona RDS o aplica la transición aditiva admitida por CD."""
from argparse import ArgumentParser
from hashlib import sha256
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit


BASE = "d4a9c1e7b3f2"
CHECKOUT = "f1e6c4a9047b"
FILENAME = f"{CHECKOUT}_checkout_idempotente.py"
FINGERPRINT = "e90bfc88d5db3bdcf41ec96e6a4d44ab7497fb08573ebc158100c27a246fb7c9"
COLUMNS = ("checkout_clave", "checkout_huella")
INDEX = "uq_pedidos_checkout_clave"
LOCK = "raiz-andina-pc3-migration"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def verify_image(directory, scripts):
    migration = (Path(directory) / "versions" / FILENAME).read_bytes().replace(b"\r\n", b"\n")
    require(scripts.get_heads() == [CHECKOUT]
            and scripts.get_revision(CHECKOUT).down_revision == BASE
            and sha256(migration).hexdigest() == FINGERPRINT,
            "La imagen no contiene exactamente la migración admitida.")


def schema(query):
    version = query("SELECT version_num FROM alembic_version").scalars().all()
    require(version in ([BASE], [CHECKOUT]), "Revisión Alembic de RDS desconocida.")
    require(query("""
        SELECT ENGINE FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'pedidos'
    """).scalar_one() == "InnoDB", "La tabla pedidos no tiene el motor esperado.")
    columns = dict((name, (data_type, length, nullable)) for name, data_type, length, nullable in query("""
        SELECT COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH, IS_NULLABLE
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'pedidos'
          AND COLUMN_NAME IN ('checkout_clave', 'checkout_huella')
    """).all())
    indexes = [tuple(row) for row in query("""
        SELECT NON_UNIQUE, SEQ_IN_INDEX, COLUMN_NAME, SUB_PART
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'pedidos'
          AND INDEX_NAME = 'uq_pedidos_checkout_clave'
        ORDER BY SEQ_IN_INDEX
    """).all()]
    if version == [BASE]:
        require(not columns and not indexes, "El esquema anterior tiene cambios parciales de checkout.")
    else:
        require(columns == dict.fromkeys(COLUMNS, ("varchar", 64, "YES"))
                and indexes == [(0, 1, COLUMNS[0], None)],
                "Las columnas o el índice único de checkout no coinciden.")
        incompatible = query("""
            SELECT EXISTS (
                SELECT 1 FROM pedidos
                WHERE (checkout_clave IS NULL) <> (checkout_huella IS NULL)
            )
        """).scalar_one()
        require(not incompatible, "Existen marcas incompatibles de idempotencia.")
    return version[0]


def transition(query, apply, upgrade):
    require(query("SELECT DATABASE()").scalar_one() == "raiz_andina", "Esquema AWS inesperado.")
    require(query("SELECT VERSION()").scalar_one().startswith("8.4."), "Se requiere MySQL 8.4.")
    require(query("SHOW SESSION STATUS LIKE 'Ssl_cipher'").one()[1], "La conexión debe usar TLS.")
    require(query("SELECT @@SESSION.foreign_key_checks").scalar_one() == 1,
            "Las claves foráneas deben verificarse.")
    require(query(f"SELECT GET_LOCK('{LOCK}', 0)").scalar_one() == 1,
            "Otra tarea mantiene el bloqueo de migración.")
    try:
        revision = schema(query)
        if apply:
            require(revision == BASE, "La revisión cambió desde el preflight.")
            upgrade()
            revision = schema(query)
            require(revision == CHECKOUT, "La migración no confirmó la revisión esperada.")
        return revision
    finally:
        query(f"SELECT RELEASE_LOCK('{LOCK}')")


def main():
    parser = ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verificar", action="store_true")
    mode.add_argument("--aplicar-checkout", action="store_true")
    options = parser.parse_args()

    endpoint = os.environ["RAIZ_AWS_RDS_HOST"]
    url = urlsplit(os.environ["DATABASE_URL"])
    require(not os.environ.get("DB_NAME_OVERRIDE")
            and os.environ.get("FLASK_ENV") == "production"
            and endpoint.endswith(".us-east-2.rds.amazonaws.com")
            and (url.hostname, url.port, url.username, url.path)
            == (endpoint, 3306, "raiz_migrator", "/raiz_andina")
            and url.scheme == "mysql+pymysql",
            "Destino AWS inesperado.")

    from alembic.script import ScriptDirectory
    from flask_migrate import upgrade as alembic_upgrade
    from sqlalchemy import text
    from app import create_app
    from app.extensions import db

    directory = "/app/migrations"
    verify_image(directory, ScriptDirectory(directory))
    with create_app("production").app_context(), db.engine.connect() as connection:
        def upgrade():
            connection.commit()
            alembic_upgrade(directory=directory, revision=CHECKOUT)
            require(connection.execute(text(f"SELECT IS_USED_LOCK('{LOCK}') = CONNECTION_ID()")).scalar_one() == 1,
                    "Se perdió el bloqueo de migración.")

        revision = transition(lambda sql: connection.execute(text(sql)), options.aplicar_checkout, upgrade)
    print(f"RAIZ_SCHEMA {revision}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        original = getattr(exc, "orig", exc)
        code = original.args[0] if original.args and isinstance(original.args[0], int) else "-"
        print(f"Tarea Alembic fallida: {type(exc).__name__} ({code})", file=sys.stderr)
        sys.exit(1)
