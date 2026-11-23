"""Prueba reproducible de ESC-22 contra MySQL 8.

Veinte mozos de la misma sede tocan "Abrir cuenta" sobre la misma mesa libre en
el mismo instante. Debe crearse exactamente 1 cuenta ABIERTA y los otros 19
intentos deben recibir 409 (bloqueo de fila SELECT ... FOR UPDATE sobre la
mesa + índice único funcional uq_cuenta_abierta_por_mesa como última defensa).

Pytest usa SQLite, que no tiene FOR UPDATE real, por eso esta verificación
vive aparte. Dos modos:

* ``DATABASE_URL_CONCURRENCIA`` (nombre de BD terminado en ``_test``): recrea
  solamente esa BD aislada. Necesita un usuario con permiso CREATE DATABASE.
* Sin esa variable: usa ``DATABASE_URL_DEV`` y NO recrea nada. Inserta filas
  propias (sede, mesa y mozos "concurrencia") y las elimina al terminar.

Uso (desde backend/):
    python scripts/verificar_cuentas_concurrentes.py [intentos]
"""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import time as time_
from threading import Barrier
from urllib.parse import urlparse


def _validar_url_test(url: str) -> str:
    nombre_bd = urlparse(url).path.lstrip("/").split("?", 1)[0]
    if not nombre_bd.endswith("_test"):
        raise SystemExit(
            "DATABASE_URL_CONCURRENCIA debe apuntar a una base aislada cuyo "
            "nombre termine en '_test'; el script la recreará."
        )
    return nombre_bd


def main(intentos: int = 20) -> int:
    url = os.getenv("DATABASE_URL_CONCURRENCIA")
    aislada = bool(url)
    if aislada:
        nombre_bd = _validar_url_test(url)
        os.environ["DATABASE_URL_DEV"] = url
    # Estas variables se fijan antes de importar la factoría de Flask.
    os.environ["USE_FAKE_REDIS"] = "1"
    os.environ["SOCKETIO_MESSAGE_QUEUE"] = ""

    if aislada:
        from sqlalchemy import create_engine, text

        servidor = url.rsplit("/", 1)[0]
        with create_engine(servidor + "/").connect() as conexion:
            conexion.execute(text(f"CREATE DATABASE IF NOT EXISTS `{nombre_bd}` CHARACTER SET utf8mb4"))

    from app import create_app
    from app.extensions import db
    from app.models.cuenta import Cuenta
    from app.models.mesa import Mesa
    from app.models.sede import Sede
    from app.models.usuario import Usuario
    from app.modules.atencion_mesa.bootstrap import crear_servicio_atencion_mesa
    from app.modules.atencion_mesa.domain.reglas import Actor, ErrorAtencionMesa

    app = create_app("development")
    if not aislada:
        # La auditoría es de solo inserción: en la BD de desarrollo no se deja rastro
        # imborrable de una prueba. En el modo aislado sí se audita (la BD se recrea).
        import app.modules.atencion_mesa.bootstrap as bootstrap_mesa

        bootstrap_mesa.registrar_auditoria = lambda *args, **kwargs: None
    sufijo = str(int(time.time()))
    with app.app_context():
        print("Base:", app.config["SQLALCHEMY_DATABASE_URI"].split("@")[-1])
        if aislada:
            db.drop_all()
            db.create_all()
        sede = Sede(nombre=f"Sede concurrencia {sufijo}", direccion="Jr. Prueba 1",
                    telefono="066000000", hora_apertura=time_(11, 0),
                    hora_cierre=time_(22, 0), activa=True)
        db.session.add(sede)
        db.session.flush()
        mesa = Mesa(sede_id=sede.id, numero=1, capacidad=4, tipo_ocasion="familiar", activo=True)
        mozos = []
        for i in range(intentos):
            mozo = Usuario(nombre=f"Mozo {i}", email=f"mozo{i}.{sufijo}@concurrencia.test",
                           rol="MOZO", sede_id=sede.id, activo=True)
            mozo.set_password("Mozo12345!")
            mozos.append(mozo)
        db.session.add_all([mesa, *mozos])
        db.session.commit()
        sede_id, mesa_id = sede.id, mesa.id
        mozo_ids = [m.id for m in mozos]

    barrera = Barrier(intentos)

    def intentar(indice: int) -> tuple[str, float]:
        with app.app_context():
            actor = Actor(mozo_ids[indice], "MOZO", sede_id)
            inicio = time.perf_counter()
            try:
                barrera.wait(timeout=15)
                inicio = time.perf_counter()
                crear_servicio_atencion_mesa().abrir_cuenta(actor, mesa_id)
                return "creada", time.perf_counter() - inicio
            except ErrorAtencionMesa as error:
                return f"error_{error.status_code}", time.perf_counter() - inicio
            finally:
                db.session.remove()

    try:
        with ThreadPoolExecutor(max_workers=intentos) as ejecutor:
            resultados = list(ejecutor.map(intentar, range(intentos)))
        with app.app_context():
            abiertas = Cuenta.query.filter_by(mesa_id=mesa_id, estado="ABIERTA").count()
            mesa_estado = db.session.get(Mesa, mesa_id).estado
    finally:
        if not aislada:
            with app.app_context():
                # Limpieza de las filas propias, en orden de dependencias.
                Cuenta.query.filter_by(mesa_id=mesa_id).delete()
                Mesa.query.filter_by(id=mesa_id).delete()
                Usuario.query.filter(Usuario.id.in_(mozo_ids)).delete(synchronize_session=False)
                Sede.query.filter_by(id=sede_id).delete()
                db.session.commit()

    creadas = sum(1 for r, _ in resultados if r == "creada")
    conflictos = sum(1 for r, _ in resultados if r == "error_409")
    otros = [r for r, _ in resultados if r not in ("creada", "error_409")]
    tiempos = sorted(t for r, t in resultados if r == "error_409")
    p95 = tiempos[max(int(len(tiempos) * 0.95) - 1, 0)] if tiempos else 0.0
    print(f"intentos={intentos} creadas={creadas} conflictos_409={conflictos} otros={otros}")
    print(f"cuentas_abiertas_en_bd={abiertas} estado_mesa={mesa_estado} p95_conflicto={p95:.3f}s")

    correcto = (
        creadas == 1 and conflictos == intentos - 1 and not otros
        and abiertas == 1 and mesa_estado == "OCUPADA" and p95 <= 1.5
    )
    print("ESC-22:", "CUMPLIDO" if correcto else "FALLÓ")
    return 0 if correcto else 1


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 20))
