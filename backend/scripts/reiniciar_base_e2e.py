"""Deja la base de los E2E (`raiz_andina_e2e`) limpia: sin tablas previas, esquema migrado hasta head y seed.

    python scripts/reiniciar_base_e2e.py

Solo puede tocar `raiz_andina_e2e`. Playwright lo ejecuta antes de arrancar el backend (ver
`frontend/playwright.config.js`), así los E2E empiezan siempre desde el mismo estado y no ensucian la
base de desarrollo.

Resguardos (cualquiera que falle detiene el script SIN ejecutar nada destructivo):
  * se niega con la configuración de producción (FLASK_ENV=production);
  * el script fija él mismo DB_NAME_OVERRIDE=raiz_andina_e2e (no depende del entorno del llamador);
  * se niega si el servidor de MySQL no es local (localhost / 127.0.0.1 / ::1);
  * comprueba la API por HTTP, la identidad MySQL y los permisos efectivos limitados al esquema de pruebas;
  * antes de CADA sentencia destructiva consulta `SELECT DATABASE()` y exige exactamente `raiz_andina_e2e`;
  * nunca ejecuta DROP DATABASE: solo borra las tablas de esa base y vuelve a crearlas con las migraciones;
  * no imprime credenciales ni la cadena de conexión (la salida del seed, que muestra las cuentas, se descarta).
"""
import contextlib
import io
import json
import os
import re
import sys
from pathlib import Path
from threading import Thread
from urllib.request import urlopen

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
        raise ReinicioNoPermitido("La conexión MySQL no apunta a la base E2E exacta.")


def verificar_grants(conexion):
    """Comprueba la cuenta efectiva y que solo tiene privilegios en el esquema E2E."""
    usuario, revocaciones_parciales = conexion.execute(
        "SELECT CURRENT_USER(), @@partial_revokes"
    ).fetchone()
    if not usuario or not usuario.split("@", 1)[0]:
        raise ReinicioNoPermitido("No se pudo confirmar el usuario efectivo de MySQL.")

    destino_exacto = "\x60" + BASE_E2E.replace("_", "\\_") + "\x60.*"
    destinos = {destino_exacto}
    if revocaciones_parciales:
        destinos.add(f"\x60{BASE_E2E}\x60.*")

    autorizado = False
    for fila in conexion.execute("SHOW GRANTS FOR CURRENT_USER()").fetchall():
        sentencia = fila[0]
        grant = re.match(r"^GRANT (.+?) ON (.+?) TO ", sentencia, re.ASCII)
        if not grant or "WITH GRANT OPTION" in sentencia.upper():
            raise ReinicioNoPermitido("El usuario MySQL tiene roles u opciones de delegación.")
        privilegios, destino = grant.groups()
        if privilegios == "USAGE" and destino == "*.*":
            continue
        if destino == f"\x60{BASE_E2E}\x60.*" and not revocaciones_parciales:
            raise ReinicioNoPermitido("El permiso del esquema E2E contiene guiones bajos sin escapar.")
        if destino not in destinos:
            raise ReinicioNoPermitido("El usuario MySQL tiene permisos fuera de la base E2E exacta.")
        autorizado = True
    if not autorizado:
        raise ReinicioNoPermitido("No se encontraron permisos exclusivos de la base E2E.")


def verificar_health(app):
    """Consulta el contrato por HTTP en un servidor local y efímero."""
    from werkzeug.serving import make_server

    with make_server("127.0.0.1", 0, app) as servidor:
        hilo = Thread(target=servidor.serve_forever, daemon=True)
        hilo.start()
        try:
            url = f"http://127.0.0.1:{servidor.server_port}/api/health"
            with urlopen(url, timeout=5) as respuesta:
                if respuesta.status != 200 or json.load(respuesta).get("database") != BASE_E2E:
                    raise ReinicioNoPermitido("La API no confirma la base E2E exacta.")
        except (OSError, ValueError, AttributeError) as error:
            raise ReinicioNoPermitido("No se pudo verificar la respuesta de la API.") from error
        finally:
            servidor.shutdown()
            hilo.join()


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


def main(*, solo_verificar=False):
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
    from sqlalchemy.exc import SQLAlchemyError
    from app import create_app
    from app.extensions import db

    try:
        app = create_app("development")
        verificar_health(app)
        with app.app_context():
            class _Conexion:  # adaptador mínimo: execute(str) -> resultado
                def __init__(self, c):
                    self._c = c

                def execute(self, sql):
                    return self._c.execute(text(sql))

            host = db.engine.url.host
            verificar_host_local(host)
            if db.engine.dialect.name != "mysql" or db.engine.url.database != BASE_E2E:
                raise ReinicioNoPermitido("La conexión configurada debe ser MySQL y apuntar a la base E2E.")
            with db.engine.connect() as c:
                conexion = _Conexion(c)
                verificar_base(conexion)
                verificar_grants(conexion)
                if solo_verificar:
                    print("API HTTP 200, base E2E y permisos exclusivos confirmados.")
                    return 0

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
    except (SQLAlchemyError, RuntimeError, OSError) as error:
        print(f"RESGUARDO: No se pudo completar la operación E2E ({type(error).__name__}).")
        return 4


if __name__ == "__main__":
    import argparse

    argumentos = argparse.ArgumentParser(description=__doc__)
    argumentos.add_argument("--verificar", action="store_true", help="Solo verifica el aislamiento.")
    sys.exit(main(solo_verificar=argumentos.parse_args().verificar))
