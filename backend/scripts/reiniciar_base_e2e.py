"""Deja la base de los E2E (`raiz_andina_e2e`) limpia: sin tablas previas, esquema migrado hasta head y seed.

    python scripts/reiniciar_base_e2e.py

Solo puede tocar `raiz_andina_e2e`. Playwright lo ejecuta antes de arrancar el backend (ver
`frontend/playwright.config.js`), así los E2E empiezan siempre desde el mismo estado y no ensucian la
base de desarrollo.

Resguardos (cualquiera que falle detiene el script SIN ejecutar nada destructivo):
  * se niega con la configuración de producción (FLASK_ENV=production);
  * el script fija él mismo DB_NAME_OVERRIDE=raiz_andina_e2e (no depende del entorno del llamador);
  * se niega si el servidor de MySQL no es local (localhost / 127.0.0.1 / ::1);
  * antes de CADA sentencia destructiva consulta `SELECT DATABASE()` y exige exactamente `raiz_andina_e2e`;
  * nunca ejecuta DROP DATABASE: solo borra las tablas de esa base y vuelve a crearlas con las migraciones;
  * no imprime credenciales ni la cadena de conexión (la salida del seed, que muestra las cuentas, se descarta).
"""
import contextlib
import io
import os
import sys
from pathlib import Path

BASE_E2E = "raiz_andina_e2e"
HOSTS_LOCALES = frozenset({"localhost", "127.0.0.1", "::1"})


class ReinicioNoPermitido(RuntimeError):
    """Un resguardo falló: no se ejecutó nada destructivo."""


def verificar_host_local(host):
    if (host or "").lower() not in HOSTS_LOCALES:
        raise ReinicioNoPermitido("El servidor de MySQL no es local: el reinicio de la base E2E se niega a correr.")


def verificar_base(conexion):
    """Guarda: la conexión debe estar apuntando a `raiz_andina_e2e` AHORA MISMO."""
    actual = conexion.execute("SELECT DATABASE()").fetchone()[0]
    if actual != BASE_E2E:
        raise ReinicioNoPermitido(f"La conexión apunta a '{actual}', no a '{BASE_E2E}'. No se ejecuta nada destructivo.")


def _ejecutar_destructiva(conexion, sentencia):
    verificar_base(conexion)
    if "DROP DATABASE" in sentencia.upper():
        raise ReinicioNoPermitido("DROP DATABASE no está permitido.")
    conexion.execute(sentencia)


def borrar_tablas(conexion):
    """Borra todas las tablas de la base E2E (no la base). Devuelve cuántas borró."""
    verificar_base(conexion)
    nombres = [f[0] for f in conexion.execute(
        "SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE'"
    ).fetchall()]
    _ejecutar_destructiva(conexion, "SET FOREIGN_KEY_CHECKS = 0")
    try:
        for nombre in nombres:
            _ejecutar_destructiva(conexion, f"DROP TABLE IF EXISTS `{nombre}`")
    finally:
        conexion.execute("SET FOREIGN_KEY_CHECKS = 1")
    return len(nombres)


def reiniciar(conexion, host, migrar, sembrar):
    """Orquesta el reinicio; `migrar` y `sembrar` son callables (inyectables en pruebas)."""
    verificar_host_local(host)
    verificar_base(conexion)
    borradas = borrar_tablas(conexion)
    verificar_base(conexion)
    migrar()
    verificar_base(conexion)
    sembrar()
    return borradas


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if os.getenv("FLASK_ENV", "development") == "production":
        print("Se niega a correr con la configuración de producción (FLASK_ENV=production).")
        return 2

    raiz = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(raiz))
    os.chdir(raiz)
    os.environ["DB_NAME_OVERRIDE"] = BASE_E2E  # lo fija el propio script; app.config lo valida contra la lista cerrada

    from flask_migrate import upgrade
    from sqlalchemy import text
    from app import create_app
    from app.extensions import db

    app = create_app("development")
    try:
        with app.app_context():
            class _Conexion:  # adaptador mínimo: execute(str) -> resultado
                def __init__(self, c):
                    self._c = c

                def execute(self, sql):
                    return self._c.execute(text(sql))

            host = db.engine.url.host
            with db.engine.connect() as c:
                conexion = _Conexion(c)

                def migrar():
                    c.commit()
                    upgrade(directory=str(raiz / "migrations"))

                def sembrar():
                    import seed

                    with contextlib.redirect_stdout(io.StringIO()):  # el seed imprime las cuentas: se descarta
                        seed.main()

                borradas = reiniciar(conexion, host, migrar, sembrar)
        print(f"Base {BASE_E2E} reiniciada: {borradas} tablas borradas, migraciones aplicadas y seed cargado.")
        return 0
    except ReinicioNoPermitido as exc:
        print(f"RESGUARDO: {exc}")
        return 3


if __name__ == "__main__":
    sys.exit(main())
