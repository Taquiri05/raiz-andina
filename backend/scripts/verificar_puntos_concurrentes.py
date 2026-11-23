"""Prueba reproducible de ESC-13 aplicada a Fidelización contra MySQL 8.

Lanza N eventos simultáneos de "pedido entregado" para el MISMO pedido y luego N
eventos simultáneos de reembolso. Debe quedar exactamente un movimiento GANADO,
un REVERTIDO y el saldo de puntos coherente (idempotencia por
UNIQUE(pedido_id, tipo) + bloqueo de la cuenta).

Pytest usa SQLite (sin FOR UPDATE real); por eso vive aparte. Usa
``DATABASE_URL_DEV`` sin recrear nada: inserta filas propias (sede, cliente y
pedido "concurrencia") y las elimina al terminar, también si algo falla.

Uso (desde backend/):
    set PYTHONPATH=.
    python scripts/verificar_puntos_concurrentes.py [intentos]
"""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import time as hora
from decimal import Decimal
from threading import Barrier


def main(intentos: int = 10) -> int:
    os.environ["USE_FAKE_REDIS"] = "1"
    os.environ["SOCKETIO_MESSAGE_QUEUE"] = ""

    from app import create_app
    from app.extensions import db
    from app.models.fidelizacion import CuentaFidelizacion, MovimientoPuntos
    from app.models.pedido import Pedido
    from app.models.sede import Sede
    from app.models.usuario import Usuario
    from app.modules.fidelizacion.bootstrap import crear_servicio_fidelizacion

    app = create_app("development")
    sufijo = str(int(time.time()))
    with app.app_context():
        print("Base:", app.config["SQLALCHEMY_DATABASE_URI"].split("@")[-1])
        sede = Sede(nombre=f"Sede puntos {sufijo}", direccion="Jr. Prueba 1", telefono="066000000",
                    hora_apertura=hora(11, 0), hora_cierre=hora(22, 0), activa=True)
        db.session.add(sede)
        db.session.flush()
        cliente = Usuario(nombre="Cliente puntos", email=f"puntos.{sufijo}@concurrencia.test",
                          rol="CLIENTE", activo=True)
        cliente.set_password("Cliente12345!")
        db.session.add(cliente)
        db.session.flush()
        pedido = Pedido(
            codigo=f"RA-{sufijo[-7:]}", sede_id=sede.id, usuario_id=cliente.id, modalidad="RECOJO",
            estado="ENTREGADO", estado_pago="CONFIRMADO", subtotal=Decimal("120.00"), descuento=0,
            costo_delivery=0, total=Decimal("120.00"),
        )
        db.session.add(pedido)
        db.session.commit()
        sede_id, cliente_id, pedido_id = sede.id, cliente.id, pedido.id

    def correr(accion):
        barrera = Barrier(intentos)

        def intento(_):
            with app.app_context():
                try:
                    barrera.wait(timeout=15)
                    return accion(crear_servicio_fidelizacion())
                except Exception as error:  # se informa, no se oculta
                    return f"error: {type(error).__name__}: {error}"
                finally:
                    db.session.remove()

        with ThreadPoolExecutor(max_workers=intentos) as ejecutor:
            return list(ejecutor.map(intento, range(intentos)))

    correcto = False
    try:
        acreditaciones = correr(lambda s: s.acreditar_pedido_entregado(pedido_id))
        reembolsos = correr(lambda s: s.revertir_por_reembolso(pedido_id))
        with app.app_context():
            ganados = MovimientoPuntos.query.filter_by(usuario_id=cliente_id, tipo="GANADO").count()
            revertidos = MovimientoPuntos.query.filter_by(usuario_id=cliente_id, tipo="REVERTIDO").count()
            cuenta = db.session.get(CuentaFidelizacion, cliente_id)
            saldo, puntos_12 = cuenta.saldo_puntos, cuenta.puntos_12_meses
        errores = [r for r in acreditaciones + reembolsos if isinstance(r, str)]
        con_puntos = sum(1 for r in acreditaciones if isinstance(r, dict) and r.get("acreditado"))
        con_reversion = sum(1 for r in reembolsos if isinstance(r, dict) and r.get("revertido"))
        print(f"intentos={intentos} acreditaciones_efectivas={con_puntos} reversiones_efectivas={con_reversion}")
        print(f"GANADO={ganados} REVERTIDO={revertidos} saldo={saldo} puntos_12_meses={puntos_12} errores={errores}")
        correcto = (
            not errores and ganados == 1 and revertidos == 1 and con_puntos == 1 and con_reversion == 1
            and saldo == 0 and puntos_12 == 0
        )
    finally:
        with app.app_context():
            MovimientoPuntos.query.filter_by(usuario_id=cliente_id).delete()
            CuentaFidelizacion.query.filter_by(usuario_id=cliente_id).delete()
            Pedido.query.filter_by(id=pedido_id).delete()
            Usuario.query.filter_by(id=cliente_id).delete()
            Sede.query.filter_by(id=sede_id).delete()
            db.session.commit()

    print("ESC-13 (Fidelización):", "CUMPLIDO" if correcto else "FALLÓ")
    return 0 if correcto else 1


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 10))
