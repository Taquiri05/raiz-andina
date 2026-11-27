"""Verifica ESC-14 dentro del backend Docker aislado de carga."""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import time, timedelta
from http.client import HTTPConnection
from threading import Barrier
from uuid import uuid4

BASE = "raiz_andina_e2e"


def _verificar_entorno() -> None:
    if os.getenv("FLASK_ENV") != "development" or os.getenv("DB_NAME_OVERRIDE") != BASE:
        raise SystemExit("Ejecuta el script dentro del backend aislado de carga.")
    http = HTTPConnection("127.0.0.1", 5000, timeout=5)
    try:
        http.request("GET", "/api/health")
        respuesta = http.getresponse()
        if respuesta.status != 200 or json.load(respuesta).get("database") != BASE:
            raise SystemExit("GET /api/health no confirmó raiz_andina_e2e. Sin escrituras.")
    finally:
        http.close()


def main() -> int:
    _verificar_entorno()
    from sqlalchemy import delete, text
    from app import create_app
    from app.core.domain.tiempo import hoy_lima
    from app.extensions import db
    from app.models.mesa import Mesa
    from app.models.reserva import Reserva
    from app.models.sede import Sede
    from app.services.reserva_service import crear_reserva
    from app.utils.exceptions import ServiceError

    app = create_app("development")
    intentos = 10
    nombre = f"ESC-14 {uuid4().hex}"
    sede_id = mesa_id = None
    datos_base = {
        "fecha": hoy_lima() + timedelta(days=30),
        "hora": time(19, 0),
        "num_personas": 4,
        "tipo_ocasion": "familiar",
    }
    barrera = Barrier(intentos)

    def verificar_base():
        if db.engine.dialect.name != "mysql" or db.session.execute(text("SELECT DATABASE()")).scalar_one() != BASE:
            raise SystemExit("La conexión SQL no corresponde a MySQL raiz_andina_e2e.")

    def intentar(indice: int) -> str:
        with app.app_context():
            try:
                barrera.wait(timeout=10)
                crear_reserva({
                    **datos_base,
                    "sede_id": sede_id,
                    "cliente_nombre": f"Cliente concurrente {indice}",
                    "cliente_contacto": f"900000{indice:03d}",
                })
                return "creada"
            except ServiceError as error:
                if error.status_code == 409 and {"lista_espera_disponible": True} in (error.detalles or []):
                    return "sin_disponibilidad_409"
                return f"error_{error.status_code}"
            finally:
                db.session.remove()

    with app.app_context():
        try:
            verificar_base()
            version = db.session.execute(text("SELECT VERSION()")).scalar_one()
            if not version.startswith("8."):
                raise SystemExit("ESC-14 requiere MySQL 8.")
            print(f"Guardas HTTP y SQL: {BASE}; MySQL {version}.")
            sede = Sede(nombre=nombre, direccion="Datos temporales ESC-14",
                        hora_apertura=time(10), hora_cierre=time(23), activa=True)
            db.session.add(sede)
            db.session.flush()
            sede_id = sede.id
            mesa = Mesa(sede_id=sede_id, numero=1, capacidad=4, tipo_ocasion="familiar", activo=True)
            db.session.add(mesa)
            db.session.flush()
            mesa_id = mesa.id
            db.session.commit()

            with ThreadPoolExecutor(max_workers=intentos) as ejecutor:
                resultados = list(ejecutor.map(intentar, range(intentos)))

            reservas = Reserva.query.filter_by(sede_id=sede_id, mesa_id=mesa_id).all()
            franja_correcta = all(r.fecha == datos_base["fecha"] and r.hora == datos_base["hora"] for r in reservas)
            print({"resultados": resultados, "reservas": len(reservas), "franja_correcta": franja_correcta})
        finally:
            db.session.rollback()
            if sede_id is not None:
                verificar_base()
                if Sede.query.filter_by(id=sede_id, nombre=nombre).first() is not None:
                    if mesa_id is not None:
                        db.session.execute(delete(Reserva).filter_by(sede_id=sede_id, mesa_id=mesa_id))
                        db.session.execute(delete(Mesa).filter_by(id=mesa_id, sede_id=sede_id))
                    db.session.execute(delete(Sede).filter_by(id=sede_id, nombre=nombre))
                    db.session.commit()
                filas = (Reserva.query.filter_by(sede_id=sede_id).count()
                         + Mesa.query.filter_by(sede_id=sede_id).count()
                         + Sede.query.filter_by(id=sede_id, nombre=nombre).count())
                if filas:
                    raise SystemExit(f"Limpieza incompleta: {filas} filas propias.")
                print("Limpieza verificada: 0 filas de esta corrida.")

    esperado = ["creada"] + ["sin_disponibilidad_409"] * (intentos - 1)
    if sorted(resultados) != sorted(esperado) or len(reservas) != 1 or not franja_correcta:
        print("FALLO: se esperaba una reserva y nueve conflictos 409 de disponibilidad.", file=sys.stderr)
        return 1
    print("OK: ESC-14, una reserva y nueve conflictos 409 de disponibilidad.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        # Evita volcar detalles de conexión o filas en el registro.
        causa = getattr(getattr(error, "orig", None), "args", ())
        codigo = f" (código MySQL {causa[0]})" if causa and isinstance(causa[0], int) else ""
        raise SystemExit(f"ESC-14 interrumpido: {type(error).__name__}{codigo}.") from None
