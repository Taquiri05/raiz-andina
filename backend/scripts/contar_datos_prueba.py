"""Cuenta los datos de prueba de la base conectada (SOLO LECTURA).

    python scripts/contar_datos_prueba.py

Muestra: base conectada, pedidos por estado, sedes (total/activas/inactivas), cuentas de prueba
y filas por tabla. No modifica nada: la sesión se abre en modo SOLO LECTURA (MySQL) y solo se
ejecutan SELECT. No imprime credenciales ni la cadena de conexión.

Respeta `DB_NAME_OVERRIDE` (lista cerrada, ver `app/core/infrastructure/base_alterna.py`), por
ejemplo para contar la base de los E2E:

    $env:DB_NAME_OVERRIDE = "raiz_andina_e2e"
    python scripts/contar_datos_prueba.py

Se niega a correr con la configuración de producción (FLASK_ENV=production).
"""
import os
import sys
from pathlib import Path

DOMINIO_SEMILLA = "@raizandina.pe"


def clasificar_cuentas(emails):
    """Función pura. Devuelve dict con `semilla` (dominio de las cuentas-semilla), `e2e`
    (el correo contiene "e2e") y `otras` (el resto, p. ej. cuentas reales registradas)."""
    semilla = e2e = otras = 0
    for email in emails:
        e = (email or "").casefold()
        if "e2e" in e:
            e2e += 1
        elif e.endswith(DOMINIO_SEMILLA):
            semilla += 1
        else:
            otras += 1
    return {"semilla": semilla, "e2e": e2e, "otras": otras}


def formatear_informe(base, pedidos_por_estado, sedes, cuentas, filas_por_tabla):
    """Función pura que arma el texto. `sedes` = (total, activas)."""
    total_sedes, activas = sedes
    lineas = [f"Base conectada: {base}", "", "Pedidos por estado:"]
    if pedidos_por_estado:
        lineas += [f"  {estado:<14} {n:>7}" for estado, n in sorted(pedidos_por_estado.items())]
    else:
        lineas.append("  (sin pedidos)")
    lineas.append(f"  {'TOTAL':<14} {sum(pedidos_por_estado.values()):>7}")
    lineas += ["", f"Sedes: total={total_sedes}  activas={activas}  inactivas={total_sedes - activas}"]
    lineas += ["", f"Cuentas: semilla={cuentas['semilla']}  e2e={cuentas['e2e']}  otras={cuentas['otras']}"]
    lineas += ["", "Filas por tabla:"]
    lineas += [f"  {t:<28} {n:>7}" for t, n in sorted(filas_por_tabla.items())]
    return "\n".join(lineas)


def recolectar(conexion):
    """Solo SELECT. `conexion.execute(sql_texto)` debe devolver un resultado iterable."""
    from sqlalchemy import text

    def escalares(sql):
        return [tuple(f) for f in conexion.execute(text(sql)).fetchall()]

    base = escalares("SELECT DATABASE()")[0][0]
    pedidos = {estado: n for estado, n in escalares("SELECT estado, COUNT(*) FROM pedidos GROUP BY estado")}
    total, activas = escalares("SELECT COUNT(*), COALESCE(SUM(activa), 0) FROM sedes")[0]
    cuentas = clasificar_cuentas([f[0] for f in escalares("SELECT email FROM usuarios")])
    tablas = [f[0] for f in escalares(
        "SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE'")]
    filas = {t: escalares(f"SELECT COUNT(*) FROM `{t}`")[0][0] for t in tablas}
    return base, pedidos, (int(total), int(activas)), cuentas, filas


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # consola de Windows (cp1252)
    config_name = os.getenv("FLASK_ENV", "development")
    if config_name == "production":
        print("Se niega a correr con la configuración de producción (FLASK_ENV=production).")
        return 2

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from sqlalchemy import text
    from app import create_app
    from app.extensions import db

    app = create_app(config_name)  # aplica DB_NAME_OVERRIDE si está definido (y valida la lista cerrada)
    with app.app_context():
        with db.engine.connect() as conexion:
            conexion.execute(text("SET SESSION TRANSACTION READ ONLY"))
            print(formatear_informe(*recolectar(conexion)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
