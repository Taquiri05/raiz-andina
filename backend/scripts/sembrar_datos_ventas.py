"""Siembra determinista de ventas exclusivamente para ``raiz_andina_e2e``.

Uso desde ``backend/``::

    .\\venv\\Scripts\\python.exe scripts\\sembrar_datos_ventas.py

No borra nada y se niega si ya existen pedidos. Inserta directamente modelos
históricos: nunca llama casos de uso ni publica eventos, correos, inventario o
fidelización.
"""
from __future__ import annotations

import os
import random
import sys
from collections import Counter
from datetime import datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy import text

BASE_E2E = "raiz_andina_e2e"
HOSTS_LOCALES = frozenset({"localhost", "127.0.0.1", "::1"})
SEMILLA = 27027
PEDIDOS_ALEATORIOS = 3000


class SiembraNoPermitida(RuntimeError):
    """Un resguardo detuvo la siembra antes de cualquier escritura."""


def verificar_host_local(host: str | None) -> None:
    if (host or "").lower() not in HOSTS_LOCALES:
        raise SiembraNoPermitida("El servidor de MySQL no es local; la siembra se niega a correr.")


def verificar_base(conexion) -> None:
    actual = conexion.execute(text("SELECT DATABASE()")).scalar_one()
    if actual != BASE_E2E:
        raise SiembraNoPermitida("La conexión no apunta a raiz_andina_e2e; no se escribe nada.")


def verificar_resguardos(*, entorno: str, host: str | None, conexion, pedidos_existentes: int) -> None:
    if entorno == "production":
        raise SiembraNoPermitida("La siembra se niega con FLASK_ENV=production.")
    verificar_host_local(host)
    verificar_base(conexion)
    if pedidos_existentes:
        raise SiembraNoPermitida("La base ya tiene pedidos; reiníciela antes con reiniciar_base_e2e.py.")


def agregar_seguro(session, objeto) -> None:
    """Stages an ORM object; no SQL is emitted until flush_seguro()."""
    session.add(objeto)


def flush_seguro(session) -> None:
    """A flush can issue INSERT; protect it too."""
    verificar_base(session.connection())
    session.flush()


def _instante(dia, hora: int, minuto: int) -> datetime:
    return datetime.combine(dia, time(hora, minuto))


def _codigo(numero: int) -> str:
    return f"RA-D{numero:06d}"


def _codigo_cupon(numero: int) -> str:
    return f"CUP{numero:07d}"


def _agregar_historial(session, pedido_id: int, estado: str, instante: datetime) -> None:
    from app.models.pedido_historial_estado import PedidoHistorialEstado

    agregar_seguro(
        session,
        PedidoHistorialEstado(
            pedido_id=pedido_id, estado_anterior=None, estado_nuevo=estado, created_at=instante
        ),
    )


def _crear_cuenta_cerrada(session, *, sede_id: int, mesa_id: int, mozo_id: int, total: Decimal, instante: datetime):
    from app.models.cuenta import Cuenta

    cuenta = Cuenta(
        sede_id=sede_id,
        mesa_id=mesa_id,
        mozo_id=mozo_id,
        estado="CERRADA",
        total=total,
        abierta_at=instante - timedelta(minutes=45),
        cerrada_at=instante,
        created_at=instante - timedelta(minutes=45),
        updated_at=instante,
    )
    agregar_seguro(session, cuenta)
    flush_seguro(session)
    return cuenta


def _crear_pedido(
    session,
    *,
    numero: int,
    sede,
    producto,
    mozo_id: int,
    mesa_id: int,
    instante: datetime,
    estado: str,
    tipo_pago: str,
    metodo: str = "TARJETA",
    descuento: Decimal = Decimal("0"),
    delivery: Decimal = Decimal("0"),
    cantidad: int = 1,
    cupon_id: int | None = None,
    por_devolver: bool = False,
    segundo_pago: Decimal | None = None,
) -> None:
    """Construye historia persistida; no usa ningún caso de uso del dominio."""
    from app.models.detalle_pedido import DetallePedido
    from app.models.pago import Pago
    from app.models.pedido import Pedido

    subtotal = Decimal(str(producto.precio)) * cantidad
    en_mesa = metodo == "EFECTIVO"
    # RN-18: un pedido EN_MESA nunca tiene delivery.
    if en_mesa:
        delivery = Decimal("0")
    total = subtotal - descuento + delivery
    cuenta = None
    if en_mesa:
        cuenta = _crear_cuenta_cerrada(
            session, sede_id=sede.id, mesa_id=mesa_id, mozo_id=mozo_id, total=total, instante=instante
        )
    pedido = Pedido(
        codigo=_codigo(numero),
        sede_id=sede.id,
        modalidad="EN_MESA" if en_mesa else ("DELIVERY" if delivery else "RECOJO"),
        invitado_nombre="Dataset ventas",
        invitado_telefono="987654321",
        invitado_email="dataset@invalid.local",
        estado=estado,
        estado_pago=(
            "REEMBOLSADO"
            if tipo_pago == "REEMBOLSADO"
            else ("CONFIRMADO" if tipo_pago in {"CONFIRMADO", "POR_DEVOLVER"} else ("PENDIENTE" if tipo_pago == "SIN_PAGO" else tipo_pago))
        ),
        subtotal=subtotal,
        descuento=descuento,
        costo_delivery=delivery,
        total=total,
        cupon_id=cupon_id,
        mesa_id=mesa_id if en_mesa else None,
        mozo_id=mozo_id if en_mesa else None,
        cuenta_id=cuenta.id if cuenta else None,
        pagado_at=instante if tipo_pago in {"CONFIRMADO", "REEMBOLSADO", "POR_DEVOLVER"} else None,
        estado_cambiado_at=instante,
        entregado_at=instante if estado == "ENTREGADO" else None,
        created_at=instante - timedelta(minutes=20),
        updated_at=instante,
    )
    agregar_seguro(session, pedido)
    flush_seguro(session)
    agregar_seguro(
        session,
        DetallePedido(
            pedido_id=pedido.id,
            producto_id=producto.id,
            nombre_producto=producto.nombre,
            cantidad=cantidad,
            precio_unitario=producto.precio,
        ),
    )
    _agregar_historial(session, pedido.id, estado, instante)
    if tipo_pago == "SIN_PAGO":
        return
    pago = Pago(
        pedido_id=pedido.id,
        cuenta_id=cuenta.id if cuenta else None,
        canal="PRESENCIAL" if en_mesa else "ONLINE",
        metodo=metodo,
        monto=total,
        estado=tipo_pago if tipo_pago != "POR_DEVOLVER" else "CONFIRMADO",
        confirmado_at=instante if tipo_pago in {"CONFIRMADO", "REEMBOLSADO", "POR_DEVOLVER"} else None,
        reembolsado_at=instante + timedelta(minutes=7) if tipo_pago == "REEMBOLSADO" else None,
        por_devolver_alertado_at=instante + timedelta(minutes=3) if por_devolver else None,
        mp_payment_id=None if en_mesa else f"dataset-{numero}",
        created_at=instante - timedelta(minutes=2),
        updated_at=instante,
    )
    agregar_seguro(session, pago)
    if segundo_pago is not None:
        agregar_seguro(
            session,
            Pago(
                pedido_id=pedido.id,
                canal="ONLINE",
                metodo="YAPE",
                monto=segundo_pago,
                estado="CONFIRMADO",
                confirmado_at=instante + timedelta(hours=2),
                mp_payment_id=f"dataset-segundo-{numero}",
                created_at=instante + timedelta(hours=2),
                updated_at=instante + timedelta(hours=2),
            ),
        )


def _sembrar_dorado(session, sedes, productos, mozos, mesas, catalogo_id, hoy) -> Counter:
    """Quince casos manuales de hoy; sus totales están documentados en docs/."""
    casos = (
        ("00:10", 1, "ENTREGADO", "CONFIRMADO", "TARJETA", 1, "0", "0", None, False),
        ("04:59", 2, "ENTREGADO", "CONFIRMADO", "EFECTIVO", 1, "0", "0", None, False),
        ("05:00", 3, "EN_PREPARACION", "CONFIRMADO", "PAGOEFECTIVO", 1, "0", "0", None, False),
        ("10:00", 1, "ENTREGADO", "CONFIRMADO", "TARJETA", 2, "0", "0", "5.00", False),
        ("12:30", 2, "ENTREGADO", "CONFIRMADO", "YAPE", 1, "5.00", "0", None, False),
        ("14:00", 3, "ENTREGADO", "REEMBOLSADO", "TARJETA", 1, "0", "0", None, False),
        ("15:00", 1, "CANCELADO", "SIN_PAGO", "TARJETA", 1, "0", "0", None, False),
        ("16:00", 2, "CANCELADO", "POR_DEVOLVER", "PAGOEFECTIVO", 1, "0", "0", None, True),
        ("17:00", 3, "RECIBIDO", "FALLIDO", "TARJETA", 1, "0", "0", None, False),
        ("18:00", 1, "RECIBIDO", "PENDIENTE", "YAPE", 1, "0", "0", None, False),
        ("19:00", 2, "ENTREGADO", "CONFIRMADO", "TARJETA", 1, "0", "5.00", "5.00", False),
        ("20:00", 3, "ENTREGADO", "CONFIRMADO", "TARJETA", 2, "5.00", "5.00", None, False),
        ("21:00", 1, "ENTREGADO", "CONFIRMADO", "YAPE", 1, "0", "0", None, False),
        ("22:00", 2, "ENTREGADO", "CONFIRMADO", "TARJETA", 1, "0", "0", None, False),
        ("23:50", 3, "ENTREGADO", "REEMBOLSADO", "YAPE", 1, "0", "0", None, False),
    )
    resumen = Counter()
    for indice, (hora_texto, sede_indice, estado, tipo_pago, metodo, cantidad, descuento, delivery, segundo, por_devolver) in enumerate(casos, start=1):
        hora, minuto = (int(valor) for valor in hora_texto.split(":"))
        sede = sedes[sede_indice - 1]
        cupon_id = None
        if indice == 5:
            from app.models.fidelizacion import Cupon

            cupon = Cupon(codigo=_codigo_cupon(indice), catalogo_id=catalogo_id, usuario_id=mozos[sede.id], estado="USADO", vence_at=_instante(hoy, 23, 59), created_at=_instante(hoy, 12, 0))
            agregar_seguro(session, cupon)
            flush_seguro(session)
            cupon_id = cupon.id
        _crear_pedido(
            session, numero=indice, sede=sede, producto=productos[sede.id][indice % len(productos[sede.id])],
            mozo_id=mozos[sede.id], mesa_id=mesas[sede.id][0], instante=_instante(hoy, hora, minuto),
            estado=estado, tipo_pago=tipo_pago, metodo=metodo, cantidad=cantidad,
            descuento=Decimal(descuento), delivery=Decimal(delivery), cupon_id=cupon_id,
            por_devolver=por_devolver, segundo_pago=Decimal(segundo) if segundo else None,
        )
        resumen[tipo_pago] += 1
    return resumen


def sembrar(session, hoy) -> Counter:
    from app.models.fidelizacion import CatalogoCupon, Cupon
    from app.models.mesa import Mesa
    from app.models.pedido import Pedido
    from app.models.producto import Producto
    from app.models.sede import Sede
    from app.models.usuario import Usuario

    conexion = session.connection()
    verificar_base(conexion)  # justo antes de la primera escritura
    if session.query(Pedido.id).first() is not None:
        raise SiembraNoPermitida("La base ya tiene pedidos; reiníciela antes con reiniciar_base_e2e.py.")
    sedes = session.query(Sede).order_by(Sede.id).limit(3).all()
    if len(sedes) != 3:
        raise SiembraNoPermitida("Se esperan las tres sedes del seed antes de sembrar ventas.")
    productos = {sede.id: session.query(Producto).filter_by(sede_id=sede.id).order_by(Producto.id).all() for sede in sedes}
    mesas = {sede.id: [mesa.id for mesa in session.query(Mesa).filter_by(sede_id=sede.id).order_by(Mesa.id).all()] for sede in sedes}
    mozos = {usuario.sede_id: usuario.id for usuario in session.query(Usuario).filter_by(rol="MOZO").all()}
    if any(not productos[sede.id] or not mesas[sede.id] or sede.id not in mozos for sede in sedes):
        raise SiembraNoPermitida("Faltan productos, mesas o mozos del seed E2E.")
    catalogo = session.query(CatalogoCupon.id).order_by(CatalogoCupon.id).first()
    if catalogo is None:
        raise SiembraNoPermitida("Falta el catálogo de cupones del seed E2E.")
    catalogo_id = catalogo[0]
    generador = random.Random(SEMILLA)
    resumen = _sembrar_dorado(session, sedes, productos, mozos, mesas, catalogo_id, hoy)
    inicio = hoy - timedelta(days=90)
    for indice in range(PEDIDOS_ALEATORIOS):
        numero = 1000 + indice
        dia = inicio + timedelta(days=indice % 90)
        sede = sedes[indice % len(sedes)]
        producto = productos[sede.id][indice % len(productos[sede.id])]
        instante = _instante(dia, 11 + generador.randrange(11), generador.randrange(60))
        selector = indice % 100
        if selector < 72:
            estado, tipo_pago = ("EN_PREPARACION" if selector % 9 == 0 else "ENTREGADO"), "CONFIRMADO"
        elif selector < 79:
            estado, tipo_pago = "ENTREGADO", "REEMBOLSADO"
        elif selector < 85:
            estado, tipo_pago = "CANCELADO", ("POR_DEVOLVER" if selector % 2 else "REEMBOLSADO")
        elif selector < 92:
            estado, tipo_pago = "CANCELADO", "SIN_PAGO"
        elif selector < 96:
            estado, tipo_pago = "RECIBIDO", "PENDIENTE"
        else:
            estado, tipo_pago = "RECIBIDO", "FALLIDO"
        cantidad = 1 + (indice % 3)
        descuento = Decimal("5.00") if indice % 11 == 0 else Decimal("0")
        delivery = Decimal("5.00") if indice % 7 == 0 else Decimal("0")
        metodo = ("EFECTIVO" if indice % 13 == 0 else ("YAPE" if indice % 3 == 0 else "TARJETA"))
        cupon_id = None
        if indice % 31 == 0:
            cupon = Cupon(codigo=_codigo_cupon(numero), catalogo_id=catalogo_id, usuario_id=mozos[sede.id], estado="USADO", vence_at=instante + timedelta(days=30), created_at=instante)
            agregar_seguro(session, cupon)
            flush_seguro(session)
            cupon_id = cupon.id
        _crear_pedido(
            session, numero=numero, sede=sede, producto=producto, mozo_id=mozos[sede.id],
            mesa_id=mesas[sede.id][indice % len(mesas[sede.id])], instante=instante, estado=estado,
            tipo_pago=tipo_pago, metodo=metodo, cantidad=cantidad, descuento=descuento, delivery=delivery,
            cupon_id=cupon_id, por_devolver=tipo_pago == "POR_DEVOLVER",
        )
        resumen[tipo_pago] += 1
        if indice and indice % 250 == 0:
            verificar_base(session.connection())  # justo antes de cada lote posterior
            flush_seguro(session)
    # Bordes explícitos del primer y último día del rango de 90 días.
    for numero, dia, hora, minuto in ((9001, inicio, 23, 50), (9002, hoy - timedelta(days=1), 0, 10)):
        sede = sedes[(numero - 9001) % 3]
        _crear_pedido(session, numero=numero, sede=sede, producto=productos[sede.id][0], mozo_id=mozos[sede.id], mesa_id=mesas[sede.id][0], instante=_instante(dia, hora, minuto), estado="ENTREGADO", tipo_pago="CONFIRMADO")
        resumen["CONFIRMADO"] += 1
    verificar_base(session.connection())
    verificar_base(session.connection())
    session.commit()
    return resumen


def main() -> int:
    if os.getenv("FLASK_ENV", "development") == "production":
        print("RESGUARDO: La siembra se niega con FLASK_ENV=production.")
        return 3
    raiz = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(raiz))
    os.chdir(raiz)
    os.environ["DB_NAME_OVERRIDE"] = BASE_E2E
    from app import create_app
    from app.core.domain.tiempo import hoy_lima
    from app.extensions import db
    from app.models.pedido import Pedido

    app = create_app("development")
    try:
        with app.app_context():
            verificar_resguardos(
                entorno=os.getenv("FLASK_ENV", "development"), host=db.engine.url.host,
                conexion=db.session.connection(), pedidos_existentes=db.session.query(Pedido.id).count(),
            )
            resultado = sembrar(db.session, hoy_lima())
        print("Siembra de ventas completada en raiz_andina_e2e.")
        print("Resumen por categoría: " + ", ".join(f"{clave}={resultado[clave]}" for clave in sorted(resultado)))
        return 0
    except SiembraNoPermitida as error:
        print(f"RESGUARDO: {error}")
        return 3


if __name__ == "__main__":
    sys.exit(main())
