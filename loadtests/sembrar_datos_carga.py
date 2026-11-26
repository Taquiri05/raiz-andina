"""Datos de carga, SOLO para `raiz_andina_e2e`. Se ejecuta dentro del contenedor, después de `seed.py`:

    docker compose ... --profile datos run --rm datos-carga

En cada una de las 3 sedes deja:
  * 50 productos en total (configurable 40–60 con CARGA_PRODUCTOS_POR_SEDE), sin imágenes;
  * un producto activo llamado «Producto de carga», que usan los pedidos de la prueba;
  * 24 pedidos visibles en cocina (configurable 20–30 con CARGA_PEDIDOS_COCINA): estados RECIBIDO, EN_PREPARACION y
    LISTO con pago CONFIRMADO, que es lo que muestra el KDS (`listar_pedidos_cocina`).

Resguardos, en este orden: no corre en producción; `GET /api/health` debe informar `raiz_andina_e2e`; el servidor
MySQL debe ser el del compose o local; antes de cada escritura `SELECT DATABASE()` debe devolver `raiz_andina_e2e`.
Es repetible (no duplica) y no llama casos de uso: no envía correos, no cobra y no mueve inventario.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

BASE_E2E = "raiz_andina_e2e"
HOSTS_PERMITIDOS = frozenset({"mysql", "localhost", "127.0.0.1", "::1"})
PRODUCTO_CARGA = "Producto de carga"
INVITADO_KDS = "Carga KDS"
ESTADOS_KDS = ("RECIBIDO", "EN_PREPARACION", "LISTO")


class SiembraNoPermitida(RuntimeError):
    """Un resguardo detuvo la siembra."""


def _entre(nombre: str, defecto: int, minimo: int, maximo: int) -> int:
    valor = int(os.getenv(nombre, str(defecto)))
    if not minimo <= valor <= maximo:
        raise SiembraNoPermitida(f"{nombre} debe estar entre {minimo} y {maximo}.")
    return valor


def verificar_api(url: str) -> None:
    try:
        with urllib.request.urlopen(f"{url.rstrip('/')}/api/health", timeout=10) as respuesta:
            base = json.load(respuesta).get("database")
    except (OSError, ValueError, AttributeError):
        base = None
    if base != BASE_E2E:
        raise SiembraNoPermitida(f"GET /api/health no informa database={BASE_E2E!r}; no se escribe nada.")


def verificar_base(session) -> None:
    from sqlalchemy import text

    if session.execute(text("SELECT DATABASE()")).scalar_one() != BASE_E2E:
        raise SiembraNoPermitida(f"La conexión no apunta a {BASE_E2E}; no se escribe nada.")


def confirmar(session) -> None:
    """Guarda justo antes de escribir: flush y commit solo sobre la base permitida."""
    verificar_base(session)
    session.commit()


def sembrar_productos(session, sede, total: int) -> None:
    from app.models.categoria import Categoria
    from app.models.producto import Producto

    categorias = session.query(Categoria).filter_by(sede_id=sede.id, activo=True).order_by(Categoria.orden).all()
    if not categorias:
        raise SiembraNoPermitida("Faltan categorías: ejecuta antes el seed (`--profile seed run --rm seed`).")
    verificar_base(session)
    nombres = {fila[0] for fila in session.query(Producto.nombre).filter_by(sede_id=sede.id).all()}

    def crear(nombre: str, indice: int) -> None:
        session.add(
            Producto(
                sede_id=sede.id,
                categoria_id=categorias[indice % len(categorias)].id,
                nombre=nombre,
                descripcion="Plato de prueba para las pruebas de carga, con una descripción de longitud realista.",
                precio=Decimal(10 + indice % 25),
                activo=True,
            )
        )
        nombres.add(nombre)

    if PRODUCTO_CARGA not in nombres:
        crear(PRODUCTO_CARGA, 0)
    indice = 0
    while len(nombres) < total:
        indice += 1
        nombre = f"Carga plato {indice:02d}"
        if nombre not in nombres:
            crear(nombre, indice)
    confirmar(session)


def sembrar_cocina(session, sede, cantidad: int, ahora) -> None:
    from app.models.detalle_pedido import DetallePedido
    from app.models.pago import Pago
    from app.models.pedido import Pedido
    from app.models.pedido_historial_estado import PedidoHistorialEstado
    from app.models.producto import Producto

    productos = session.query(Producto).filter_by(sede_id=sede.id, activo=True).order_by(Producto.id).all()
    for numero in range(1, cantidad + 1):
        codigo = f"CG{sede.id}-{numero:03d}"
        verificar_base(session)
        if session.query(Pedido.id).filter_by(codigo=codigo).first():
            continue
        estado = ESTADOS_KDS[numero % len(ESTADOS_KDS)]
        producto = productos[numero % len(productos)]
        pagado = ahora - timedelta(minutes=numero)
        total = Decimal(str(producto.precio)) * 2
        pedido = Pedido(
            codigo=codigo,
            sede_id=sede.id,
            modalidad="RECOJO",
            invitado_nombre=INVITADO_KDS,
            invitado_telefono="900000000",
            invitado_email="kds@ejemplo.test",
            estado=estado,
            estado_pago="CONFIRMADO",
            subtotal=total,
            descuento=Decimal("0"),
            costo_delivery=Decimal("0"),
            total=total,
            pagado_at=pagado,
            estado_cambiado_at=pagado,
            created_at=pagado,
            updated_at=pagado,
        )
        session.add(pedido)
        verificar_base(session)
        session.flush()
        session.add(
            DetallePedido(
                pedido_id=pedido.id,
                producto_id=producto.id,
                nombre_producto=producto.nombre[:100],
                cantidad=2,
                precio_unitario=producto.precio,
            )
        )
        session.add(
            PedidoHistorialEstado(pedido_id=pedido.id, estado_anterior=None, estado_nuevo=estado, created_at=pagado)
        )
        session.add(
            Pago(
                pedido_id=pedido.id,
                canal="ONLINE",
                metodo="TARJETA",
                monto=total,
                estado="CONFIRMADO",
                confirmado_at=pagado,
                mp_payment_id=f"carga-{codigo}",
                created_at=pagado,
                updated_at=pagado,
            )
        )
        confirmar(session)


def main() -> int:
    try:
        if os.getenv("FLASK_ENV", "development") == "production":
            raise SiembraNoPermitida("La siembra de carga se niega con FLASK_ENV=production.")
        productos = _entre("CARGA_PRODUCTOS_POR_SEDE", 50, 40, 60)
        cocina = _entre("CARGA_PEDIDOS_COCINA", 24, 20, 30)
        verificar_api(os.getenv("CARGA_API_URL", "http://backend:5000"))

        backend = Path(os.getenv("CARGA_BACKEND_DIR", "/app"))
        sys.path.insert(0, str(backend))
        os.chdir(backend)
        os.environ["DB_NAME_OVERRIDE"] = BASE_E2E  # create_app lo valida contra su lista cerrada
        from app import create_app
        from app.core.domain.tiempo import ahora_columna
        from app.extensions import db, get_redis
        from app.models.sede import Sede
        from app.modules.menu.infrastructure.carta_cache import RedisCartaCache

        app = create_app("development")
        with app.app_context():
            if (db.engine.url.host or "").lower() not in HOSTS_PERMITIDOS:
                raise SiembraNoPermitida("El servidor de MySQL no es el del entorno de carga ni local.")
            verificar_base(db.session)
            sedes = db.session.query(Sede).order_by(Sede.id).limit(3).all()
            if len(sedes) != 3:
                raise SiembraNoPermitida("Se esperan las tres sedes del seed antes de sembrar la carga.")
            cache = RedisCartaCache(get_redis)
            for sede in sedes:
                sembrar_productos(db.session, sede, productos)
                sembrar_cocina(db.session, sede, cocina, ahora_columna())
                cache.invalidar_sede(sede.id)
                print(f"Sede {sede.id}: {productos} productos como mínimo y {cocina} pedidos en cocina.")
        print(f"Datos de carga listos en {BASE_E2E}.")
        return 0
    except SiembraNoPermitida as error:
        print(f"RESGUARDO: {error}")
        return 3


if __name__ == "__main__":
    sys.exit(main())
