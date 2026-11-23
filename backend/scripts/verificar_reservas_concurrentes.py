"""Prueba reproducible de ESC-14 contra una base MySQL 8 aislada.

Usa DATABASE_URL_CONCURRENCIA, que debe apuntar a una BD cuyo nombre termine
en ``_test``. El script recrea solamente esa BD, lanza N hilos que intentan
reservar la única mesa disponible y exige una sola reserva confirmada.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, time, timedelta
from threading import Barrier
from urllib.parse import urlparse


def _validar_url_test(url: str) -> None:
    nombre_bd = urlparse(url).path.lstrip("/").split("?", 1)[0]
    if not nombre_bd.endswith("_test"):
        raise SystemExit(
            "DATABASE_URL_CONCURRENCIA debe apuntar a una base aislada cuyo "
            "nombre termine en '_test'; el script la recreará."
        )


def main(intentos: int = 10) -> int:
    url = os.getenv("DATABASE_URL_CONCURRENCIA")
    if not url:
        raise SystemExit("Define DATABASE_URL_CONCURRENCIA con una URL MySQL 8 de pruebas.")
    _validar_url_test(url)

    # Estas variables se fijan antes de importar la factoría de Flask.
    os.environ["DATABASE_URL_DEV"] = url
    os.environ["USE_FAKE_REDIS"] = "1"
    os.environ["SOCKETIO_MESSAGE_QUEUE"] = ""

    from app import create_app
    from app.extensions import db
    from app.models.mesa import Mesa
    from app.models.reserva import Reserva
    from app.services.reserva_service import crear_reserva
    from app.utils.exceptions import ServiceError

    app = create_app("development")
    fecha = date.today() + timedelta(days=30)
    datos_base = {
        "fecha": fecha,
        "hora": time(19, 0),
        "num_personas": 4,
        "tipo_ocasion": "familiar",
    }

    with app.app_context():
        db.drop_all()
        db.create_all()
        db.session.add(Mesa(numero=1, capacidad=4, tipo_ocasion="familiar", activo=True))
        db.session.commit()

    barrera = Barrier(intentos)

    def intentar(indice: int) -> str:
        with app.app_context():
            try:
                barrera.wait(timeout=10)
                crear_reserva({
                    **datos_base,
                    "cliente_nombre": f"Cliente concurrente {indice}",
                    "cliente_contacto": f"900000{indice:03d}",
                })
                return "confirmada"
            except ServiceError as error:
                if error.status_code == 409:
                    return "sin_disponibilidad"
                return f"error_{error.status_code}"
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=intentos) as ejecutor:
        resultados = list(ejecutor.map(intentar, range(intentos)))

    with app.app_context():
        reservas = Reserva.query.count()
        db.session.remove()

    print({"resultados": resultados, "reservas": reservas})
    esperado = ["confirmada"] + ["sin_disponibilidad"] * (intentos - 1)
    if sorted(resultados) != sorted(esperado) or reservas != 1:
        print("FALLO: se esperaba exactamente una reserva confirmada.", file=sys.stderr)
        return 1
    print("OK: ESC-14 confirmado con una sola reserva concurrente.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
