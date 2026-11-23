"""Verificación reproducible de ESC-15 contra MySQL 8 aislado.

Ejecutar con ``DATABASE_URL_CONCURRENCIA`` apuntando a una base cuyo nombre
termine en ``_test``. El script recrea solo esa base, crea 20 pagos pendientes
del mismo insumo y los confirma a la vez. Debe quedar un movimiento de venta
por pedido y ``stock_actual == suma(movimientos)``.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import time
from decimal import Decimal
from threading import Barrier
from urllib.parse import urlparse


def _validar_url_test(url: str) -> None:
    nombre = urlparse(url).path.lstrip("/").split("?", 1)[0]
    if not nombre.endswith("_test"):
        raise SystemExit("DATABASE_URL_CONCURRENCIA debe terminar en _test.")


def main(intentos: int = 20) -> int:
    url = os.getenv("DATABASE_URL_CONCURRENCIA")
    if not url:
        raise SystemExit("Define DATABASE_URL_CONCURRENCIA con una URL MySQL 8 de pruebas.")
    _validar_url_test(url)
    os.environ["DATABASE_URL_DEV"] = url
    os.environ["USE_FAKE_REDIS"] = "1"
    os.environ["SOCKETIO_MESSAGE_QUEUE"] = ""

    from app import create_app
    from app.extensions import db
    from app.models.categoria import Categoria
    from app.models.detalle_pedido import DetallePedido
    from app.models.insumo import Insumo
    from app.models.movimiento_inventario import MovimientoInventario
    from app.models.pago import Pago
    from app.models.pedido import Pedido
    from app.models.producto import Producto
    from app.models.receta import Receta
    from app.models.sede import Sede
    from app.services import pago_service

    app = create_app("development")
    with app.app_context():
        db.drop_all()
        db.create_all()
        sede = Sede(nombre="Sede concurrencia", direccion="Prueba", telefono="000", hora_apertura=time(10), hora_cierre=time(22), activa=True)
        db.session.add(sede)
        db.session.flush()
        categoria = Categoria(sede_id=sede.id, nombre="Prueba concurrencia", orden=1, activo=True)
        db.session.add(categoria)
        db.session.flush()
        producto = Producto(sede_id=sede.id, categoria_id=categoria.id, nombre="Producto concurrente", precio=Decimal("10"), activo=True)
        db.session.add(producto)
        db.session.flush()
        insumo = Insumo(sede_id=sede.id, nombre="Insumo concurrente", unidad="UNIDAD", stock_actual=Decimal(str(intentos * 2)), stock_minimo=Decimal("0"))
        db.session.add(insumo)
        db.session.flush()
        db.session.add_all([
            Receta(producto_id=producto.id, insumo_id=insumo.id, cantidad=Decimal("1")),
            MovimientoInventario(insumo_id=insumo.id, tipo="ENTRADA", cantidad=Decimal(str(intentos * 2)), stock_resultante=Decimal(str(intentos * 2)), motivo="Stock inicial"),
        ])
        externos = []
        for indice in range(intentos):
            pedido = Pedido(codigo=f"RA-C{indice:06d}", sede_id=sede.id, invitado_nombre="Prueba", invitado_telefono="900000000", modalidad="RECOJO", estado="RECIBIDO", estado_pago="PENDIENTE", subtotal=Decimal("10"), descuento=0, costo_delivery=0, total=Decimal("10"))
            db.session.add(pedido)
            db.session.flush()
            db.session.add(DetallePedido(pedido_id=pedido.id, producto_id=producto.id, nombre_producto=producto.nombre, precio_unitario=Decimal("10"), cantidad=1))
            externo = f"mp-inventario-{indice}"
            externos.append(externo)
            db.session.add(Pago(pedido_id=pedido.id, metodo="TARJETA", monto=Decimal("10"), estado="PENDIENTE", mp_payment_id=externo))
        db.session.commit()
        insumo_id = insumo.id

    barrera = Barrier(intentos)

    def confirmar(externo: str) -> str:
        with app.app_context():
            try:
                barrera.wait(timeout=15)
                return pago_service._aplicar_estado_pago_verificado(
                    externo, {"encontrado": True, "exitoso": True}
                )["estado"]
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=intentos) as ejecutor:
        resultados = list(ejecutor.map(confirmar, externos))

    with app.app_context():
        insumo = db.session.get(Insumo, insumo_id)
        movimientos = MovimientoInventario.query.filter_by(insumo_id=insumo_id).all()
        pagos_confirmados = Pago.query.filter_by(estado="CONFIRMADO").count()
        suma = sum((movimiento.cantidad for movimiento in movimientos), Decimal("0"))
        db.session.remove()

    salida = {"resultados": resultados, "pagos_confirmados": pagos_confirmados, "movimientos": len(movimientos), "stock_actual": str(insumo.stock_actual), "suma_movimientos": str(suma)}
    print(salida)
    correcto = resultados == ["CONFIRMADO"] * intentos and pagos_confirmados == intentos and len(movimientos) == intentos + 1 and insumo.stock_actual == suma
    if not correcto:
        print("FALLO: se perdió o duplicó un descuento de inventario.", file=sys.stderr)
        return 1
    print("OK: ESC-15 confirmado con 20 pagos simultáneos.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
