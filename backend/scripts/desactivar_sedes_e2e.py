"""Desactiva las sedes "Sede E2E ..." que las pruebas E2E antiguas dejaron activas (solo desarrollo).

Limpieza única. No es un endpoint ni se usa en producción.

    python scripts/desactivar_sedes_e2e.py            # dry-run: solo muestra qué haría
    python scripts/desactivar_sedes_e2e.py --aplicar  # desactiva (activa = 0); nunca borra

Reglas:
  * Selecciona únicamente sedes ACTIVAS cuyo nombre empieza por "Sede E2E " (con el espacio)
    y tiene algo después del prefijo.
  * Nunca toca "Sede 1", "Sede 2", "Sede 3" ni "E2E Sede Inactiva (no usar)".
  * Si un nombre activo menciona "e2e" pero no encaja exactamente, no lo toca y lo lista aparte.
  * Es idempotente: una segunda ejecución no encuentra nada que desactivar.
  * Se niega a correr con la configuración de producción (mismo FLASK_ENV que usa run.py).
"""
import argparse
import os
import sys
from pathlib import Path

PREFIJO_E2E = "Sede E2E "
EXCLUIDAS = frozenset({"Sede 1", "Sede 2", "Sede 3", "E2E Sede Inactiva (no usar)"})


def clasificar_sedes(sedes):
    """Función pura. `sedes`: iterable de dicts con `id`, `nombre` y `activa`.

    Devuelve (seleccionadas, excluidas, no_tocadas), cada una como lista de dicts:
      * seleccionadas: activas con nombre "Sede E2E <algo>"; son las que se desactivan.
      * excluidas: las protegidas por nombre exacto.
      * no_tocadas: activas que mencionan "e2e" pero no cumplen el patrón exacto (dudosas).
    """
    seleccionadas, excluidas, no_tocadas = [], [], []
    for sede in sedes:
        nombre = sede["nombre"]
        if nombre in EXCLUIDAS:
            excluidas.append(sede)
        elif not sede["activa"]:
            continue  # ya desactivada: idempotencia
        elif nombre.startswith(PREFIJO_E2E) and nombre[len(PREFIJO_E2E):].strip():
            seleccionadas.append(sede)
        elif "e2e" in nombre.casefold():
            no_tocadas.append(sede)
    return seleccionadas, excluidas, no_tocadas


def seleccionar_sedes_e2e(sedes):
    """Solo las sedes que se desactivarían."""
    return clasificar_sedes(sedes)[0]


def _conteos(sedes):
    return len(sedes), sum(1 for s in sedes if s["activa"])


def _linea(sede):
    return f"  - id={sede['id']}  {sede['nombre']}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--aplicar", action="store_true", help="desactiva de verdad (sin esta opción es dry-run)")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # consola de Windows (cp1252)

    config_name = os.getenv("FLASK_ENV", "development")
    if config_name == "production":
        print("Se niega a correr con la configuración de producción (FLASK_ENV=production).")
        return 2

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app import create_app
    from app.extensions import db
    from app.models.sede import Sede

    app = create_app(config_name)
    with app.app_context():
        filas = Sede.query.order_by(Sede.id).all()
        sedes = [{"id": s.id, "nombre": s.nombre, "activa": bool(s.activa)} for s in filas]
        seleccionadas, excluidas, no_tocadas = clasificar_sedes(sedes)
        total, activas = _conteos(sedes)

        print(f"Modo: {'APLICAR' if args.aplicar else 'DRY-RUN (no cambia nada)'}  |  configuración: {config_name}")
        print(f"\nSedes a desactivar ({len(seleccionadas)}):")
        print("\n".join(_linea(s) for s in seleccionadas) or "  (ninguna)")
        print(f"\nExcluidas por nombre exacto ({len(excluidas)}):")
        print("\n".join(_linea(s) + ("  [activa]" if s["activa"] else "  [inactiva]") for s in excluidas) or "  (ninguna)")
        print(f"\nNo tocadas por dudas ({len(no_tocadas)}):")
        print("\n".join(_linea(s) for s in no_tocadas) or "  (ninguna)")

        print(f"\nAntes:   total={total}  activas={activas}")
        if args.aplicar and seleccionadas:
            ids = [s["id"] for s in seleccionadas]
            Sede.query.filter(Sede.id.in_(ids)).update({Sede.activa: False}, synchronize_session=False)
            db.session.commit()
            sedes = [{"id": s.id, "nombre": s.nombre, "activa": bool(s.activa)} for s in Sede.query.all()]
            print(f"Después: total={_conteos(sedes)[0]}  activas={_conteos(sedes)[1]}")
        else:
            proyectadas = activas - len(seleccionadas)
            etiqueta = "Después" if args.aplicar else "Después (proyectado)"
            print(f"{etiqueta}: total={total}  activas={proyectadas}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
