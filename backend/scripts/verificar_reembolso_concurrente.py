"""Concurrencia del reembolso (HU-30, HU-24) contra el MySQL de DESARROLLO.

pytest usa SQLite, que ignora FOR UPDATE: esto es lo que demuestra los bloqueos reales (pago -> pedido).

    python scripts/verificar_reembolso_concurrente.py

* Usa una sede de nombre FIJO ("E2E Sede Reembolso (no usar)"): la crea si falta, la reactiva si existe y la
  deja DESACTIVADA al terminar. También reutiliza una categoría, un producto, un insumo (con receta), un cliente
  y un cupón de catálogo de nombre fijo; no crea sedes nuevas en cada ejecución.
* Los pedidos, pagos («dev-…»), cupones usados, movimientos de stock y auditorías que crea se borran al terminar.
* La pasarela es SIMULADA (se inyecta un selector propio): nunca llama a Mercado Pago ni a la red.
* Se niega a correr con la configuración de producción. Fija SOCKETIO_MESSAGE_QUEUE="" para no ralentizar los
  avisos en vivo con un Redis inexistente.
* Cada escenario se repite REPETICIONES veces (20 por defecto) con hilos sincronizados por una barrera y una
  sesión de base de datos independiente por hilo. Termina con código distinto de 0 si algo falla.
"""
import os
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from threading import Barrier

NOMBRE_SEDE = "E2E Sede Reembolso (no usar)"
EMAIL_CLIENTE = "reembolso.concurrente@example.com"
NOMBRE_CATALOGO = "E2E Cupón Reembolso (no usar)"
REPETICIONES = int(os.getenv("REPETICIONES", "20"))
STOCK_INICIAL = Decimal("100")


def _contexto():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    config_name = os.getenv("FLASK_ENV", "development")
    if config_name == "production":
        raise SystemExit("Se niega a correr con la configuración de producción (FLASK_ENV=production).")
    os.environ["USE_FAKE_REDIS"] = "1"
    os.environ["SOCKETIO_MESSAGE_QUEUE"] = ""
    from app import create_app

    return create_app(config_name)


class PasarelaContada:
    """Pasarela simulada: cuenta las llamadas y puede tardar (retardo en segundos)."""

    def __init__(self):
        self.retardo = 0.0
        self.llamadas = 0
        self._cerrojo = threading.Lock()

    def reembolsar_total(self, mp_payment_id, monto, clave):
        from app.modules.pagos.application.reembolso import ResultadoPasarela

        with self._cerrojo:
            self.llamadas += 1
        if self.retardo:
            time.sleep(self.retardo)
        return ResultadoPasarela(f"dev-refund-{uuid.uuid4().hex[:12]}", Decimal(str(monto)))


class SelectorFijo:
    def __init__(self, pasarela):
        self.pasarela = pasarela

    def para(self, mp_payment_id):
        return self.pasarela


def main() -> int:
    app = _contexto()
    from app.core.domain.tiempo import ahora_columna
    from app.core.events import subscribe
    from app.extensions import db
    from app.models.auditoria import Auditoria
    from app.models.categoria import Categoria
    from app.models.detalle_pedido import DetallePedido
    from app.models.fidelizacion import CatalogoCupon, Cupon, MovimientoPuntos
    from app.models.insumo import Insumo
    from app.models.movimiento_inventario import MovimientoInventario
    from app.models.pago import Pago
    from app.models.pedido import Pedido
    from app.models.pedido_historial_estado import PedidoHistorialEstado
    from app.models.producto import Producto
    from app.models.receta import Receta
    from app.models.sede import Sede
    from app.models.usuario import Usuario
    from app.modules.inventario.infrastructure.repositories import SqlAlchemyOperacionesInventario
    from app.modules.menu.bootstrap import crear_servicio_menu
    from app.modules.pagos.domain.reembolso import ErrorReembolso
    from app.modules.pagos.reembolso_bootstrap import crear_servicio_reembolsos
    from app.modules.pedidos.application.cancelar_cliente import CredencialesCliente
    from app.modules.pedidos.bootstrap import crear_cancelar_pedido_cliente
    from app.modules.pedidos.domain.errores import ErrorPedidos
    from app.modules.pedidos.infrastructure.operaciones import cambiar_estado_pedido
    from app.services.auditoria_service import registrar_auditoria
    from app.utils.exceptions import ServiceError
    from datetime import time as hora_del_dia

    # --- datos fijos (se crean si faltan) -------------------------------------------------------------------
    ids = {}
    with app.app_context():
        sede = Sede.query.filter_by(nombre=NOMBRE_SEDE).first()
        if sede is None:
            sede = Sede(nombre=NOMBRE_SEDE, direccion="Jr. Reembolso 1, Ayacucho", telefono=None,
                        hora_apertura=hora_del_dia(8, 0), hora_cierre=hora_del_dia(23, 0), activa=True)
            db.session.add(sede)
        sede.activa = True
        db.session.commit()
        ids["sede"] = sede.id
        categoria = Categoria.query.filter_by(sede_id=sede.id, nombre="E2E Reembolso (no usar)").first()
        if categoria is None:
            categoria = Categoria(sede_id=sede.id, nombre="E2E Reembolso (no usar)", descripcion="Datos del script de concurrencia",
                                  orden=999, activo=True)
            db.session.add(categoria)
            db.session.commit()
        producto = Producto.query.filter_by(sede_id=sede.id, nombre="Plato Reembolso").first()
        if producto is None:
            producto = Producto(sede_id=sede.id, nombre="Plato Reembolso", descripcion="Prueba", precio=Decimal("10"),
                                activo=True, categoria_id=categoria.id)
            db.session.add(producto)
            db.session.commit()
        insumo = Insumo.query.filter_by(sede_id=sede.id, nombre="Insumo Reembolso").first()
        if insumo is None:
            insumo = Insumo(sede_id=sede.id, nombre="Insumo Reembolso", unidad="KG", stock_actual=STOCK_INICIAL,
                            stock_minimo=Decimal("1"))
            db.session.add(insumo)
            db.session.commit()
        if not Receta.query.filter_by(producto_id=producto.id, insumo_id=insumo.id).first():
            db.session.add(Receta(producto_id=producto.id, insumo_id=insumo.id, cantidad=Decimal("2")))
            db.session.commit()
        cliente = Usuario.query.filter_by(email=EMAIL_CLIENTE).first()
        if cliente is None:
            cliente = Usuario(nombre="Cliente Reembolso", email=EMAIL_CLIENTE, rol="CLIENTE", activo=True)
            cliente.set_password("Reembolso-" + uuid.uuid4().hex)  # contraseña aleatoria que nadie conoce
            db.session.add(cliente)
        cliente.activo = True
        db.session.commit()
        catalogo = CatalogoCupon.query.filter_by(nombre=NOMBRE_CATALOGO).first()
        if catalogo is None:
            catalogo = CatalogoCupon(nombre=NOMBRE_CATALOGO, puntos_requeridos=100, tipo_descuento="MONTO",
                                     valor=Decimal("1"), monto_minimo_pedido=Decimal("0"), vigencia_dias=30,
                                     nivel_minimo="BRONCE", activo=False)
            db.session.add(catalogo)
            db.session.commit()
        admin = Usuario.query.filter_by(rol="SUPER_ADMIN").first()
        ids.update(categoria=categoria.id, producto=producto.id, insumo=insumo.id, cliente=cliente.id,
                   catalogo=catalogo.id, admin=admin.id if admin else None)

    # --- contador de eventos publicados ---------------------------------------------------------------------
    cerrojo = threading.Lock()
    contador = {"pago_reembolsado": 0, "pedido_estado_cambiado": 0}

    def contar(nombre):
        def _al_recibir(datos):
            with cerrojo:
                contador[nombre] += 1
        return _al_recibir

    subscribe("pago_reembolsado", contar("pago_reembolsado"))
    subscribe("pedido_estado_cambiado", contar("pedido_estado_cambiado"))

    pasarela = PasarelaContada()
    app.extensions["selector_reembolso"] = SelectorFijo(pasarela)

    # --- utilidades -----------------------------------------------------------------------------------------
    def nuevo_pedido():
        """Pedido RECIBIDO pagado en línea (pago «dev-»), con cupón USADO y el stock ya descontado."""
        with app.app_context():
            ahora = ahora_columna()
            insumo = db.session.get(Insumo, ids["insumo"])
            insumo.stock_actual = STOCK_INICIAL
            pedido = Pedido(
                codigo=Pedido.generar_codigo(), sede_id=ids["sede"], usuario_id=ids["cliente"], modalidad="RECOJO",
                estado="RECIBIDO", estado_pago="CONFIRMADO", subtotal=Decimal("10"), descuento=0, costo_delivery=0,
                total=Decimal("10"), tiempo_estimado_min=15, estado_cambiado_at=ahora, pagado_at=ahora,
            )
            db.session.add(pedido)
            db.session.flush()
            db.session.add(DetallePedido(pedido_id=pedido.id, producto_id=ids["producto"], nombre_producto="Plato Reembolso",
                                         cantidad=1, precio_unitario=Decimal("10")))
            cupon = Cupon(codigo=uuid.uuid4().hex[:10].upper(), catalogo_id=ids["catalogo"], usuario_id=ids["cliente"],
                          estado="USADO", vence_at=ahora + timedelta(days=10))
            db.session.add(cupon)
            db.session.flush()
            pedido.cupon_id = cupon.id
            pago = Pago(pedido_id=pedido.id, metodo="TARJETA", canal="ONLINE", monto=Decimal("10"), estado="CONFIRMADO",
                        mp_payment_id=f"dev-{uuid.uuid4().hex[:24]}", confirmado_at=ahora,
                        comprobante_numero=None)
            db.session.add(pago)
            db.session.commit()
            inventario = SqlAlchemyOperacionesInventario(db.session, crear_servicio_menu(), registrar_auditoria)
            inventario.descontar_por_venta(db.session.get(Pedido, pedido.id))
            db.session.commit()
            salida = (pedido.id, pago.id, cupon.id)
            db.session.remove()
        with cerrojo:
            for clave in contador:
                contador[clave] = 0
        pasarela.llamadas = 0
        return salida

    def observar(pedido_id, pago_id, cupon_id):
        with app.app_context():
            db.session.expire_all()
            pago, pedido = db.session.get(Pago, pago_id), db.session.get(Pedido, pedido_id)
            salida = {
                "pago": pago.estado, "pedido": pedido.estado, "estado_pago": pedido.estado_pago,
                "reversiones": MovimientoInventario.query.filter_by(pedido_id=pedido_id, tipo="REVERSION").count(),
                "stock": db.session.get(Insumo, ids["insumo"]).stock_actual,
                "cupon": db.session.get(Cupon, cupon_id).estado,
                "auditorias": Auditoria.query.filter_by(entidad="pagos", entidad_id=pago_id, accion="REEMBOLSAR").count(),
                "eventos": dict(contador), "llamadas_pasarela": pasarela.llamadas,
            }
            db.session.remove()
        return salida

    def en_paralelo(tareas):
        """Cada tarea es (retardo_en_segundos, funcion). Todas pasan una barrera y luego esperan su retardo."""
        barrera = Barrier(len(tareas))

        def correr(par):
            retardo, tarea = par
            with app.app_context():
                try:
                    barrera.wait(timeout=30)
                    if retardo:
                        time.sleep(retardo)
                    return ("ok", tarea())
                except ErrorReembolso as error:
                    return ("negocio", error.codigo, error.status_code)
                except ErrorPedidos as error:
                    return ("negocio", error.codigo or "ErrorPedidos", error.status_code)
                except ServiceError as error:
                    return ("negocio", "ServiceError", error.status_code)
                except Exception as error:  # noqa: BLE001 - un interbloqueo u otro fallo debe verse
                    return ("error", f"{type(error).__name__}: {str(error)[:120]}")
                finally:
                    db.session.remove()

        with ThreadPoolExecutor(max_workers=len(tareas)) as ejecutor:
            return list(ejecutor.map(correr, tareas))

    def reembolso_admin(pago_id):
        return lambda: crear_servicio_reembolsos().reembolsar(
            pago_id, origen="admin", usuario_id=ids["admin"], motivo="verificación de concurrencia")

    def cancelacion_cliente(pedido_id):
        return lambda: crear_cancelar_pedido_cliente().ejecutar(
            pedido_id, CredencialesCliente(usuario_id=ids["cliente"], rol="CLIENTE"))

    def efectos_una_sola_vez(obs):
        auditoria_esperada = 1 if ids["admin"] else 0
        return (
            obs["pago"] == "REEMBOLSADO" and obs["pedido"] == "CANCELADO" and obs["estado_pago"] == "REEMBOLSADO"
            and obs["reversiones"] == 1 and obs["stock"] == STOCK_INICIAL and obs["cupon"] == "DISPONIBLE"
            and obs["eventos"]["pago_reembolsado"] == 1 and obs["llamadas_pasarela"] == 1
            and obs["auditorias"] in (auditoria_esperada, 0)
        )

    # --- escenarios -----------------------------------------------------------------------------------------
    def escenario_1():
        """Dos reembolsos del administrador del mismo pago a la vez: un reembolso, un evento, el otro 409."""
        pedido_id, pago_id, cupon_id = nuevo_pedido()
        pasarela.retardo = 0.05
        resultados = en_paralelo([(0, reembolso_admin(pago_id)), (0, reembolso_admin(pago_id))])
        obs = observar(pedido_id, pago_id, cupon_id)
        oks = [r for r in resultados if r[0] == "ok"]
        perdedor = [r for r in resultados if r[0] == "negocio" and r[1] == "YA_REEMBOLSADO" and r[2] == 409]
        valido = len(oks) == 1 and len(perdedor) == 1 and efectos_una_sola_vez(obs)
        return valido, (resultados, obs)

    def escenario_2():
        """Reembolso del administrador contra cancelación del cliente (mismo pedido RECIBIDO)."""
        pedido_id, pago_id, cupon_id = nuevo_pedido()
        pasarela.retardo = 0.05
        resultados = en_paralelo([(0, reembolso_admin(pago_id)), (0, cancelacion_cliente(pedido_id))])
        obs = observar(pedido_id, pago_id, cupon_id)
        oks = [r for r in resultados if r[0] == "ok"]
        errores_de_estado = [r for r in resultados if r[0] == "negocio" and r[2] in (409, 422)]
        sin_fallos = not [r for r in resultados if r[0] == "error"]
        valido = len(oks) == 1 and len(errores_de_estado) == 1 and sin_fallos and efectos_una_sola_vez(obs)
        return valido, (resultados, obs)

    def escenario_3():
        """Pasarela lenta (1 a 2 s): una segunda petición espera el bloqueo y un cambio de estado también."""
        pedido_id, pago_id, cupon_id = nuevo_pedido()
        pasarela.retardo = 1.0 + (hash(pago_id) % 10) / 10  # entre 1,0 y 1,9 s
        inicio = time.monotonic()
        resultados = en_paralelo([
            (0, reembolso_admin(pago_id)),
            (0.3, reembolso_admin(pago_id)),
            (0.4, lambda: cambiar_estado_pedido(pedido_id, "EN_PREPARACION", None, ids["admin"], "SUPER_ADMIN")),
        ])
        demora = round(time.monotonic() - inicio, 2)
        pasarela.retardo = 0.0
        obs = observar(pedido_id, pago_id, cupon_id)
        oks = [r for r in resultados if r[0] == "ok"]
        sin_fallos = not [r for r in resultados if r[0] == "error"]
        # El primero reembolsa; el segundo ve REEMBOLSADO (409); el cambio de estado espera al pedido y ve CANCELADO.
        valido = (len(oks) == 1 and sin_fallos and resultados[0][0] == "ok" and resultados[1][:2] == ("negocio", "YA_REEMBOLSADO")
                  and resultados[2][0] == "negocio" and obs["pedido"] == "CANCELADO" and demora < 15
                  and efectos_una_sola_vez(obs))
        return valido, (resultados, obs, demora)

    escenarios = [
        ("1. dos reembolsos del admin del mismo pago -> un reembolso, un evento, el otro 409", escenario_1),
        ("2. reembolso del admin contra cancelación del cliente -> exactamente UN reembolso, sin interbloqueo", escenario_2),
        ("3. pasarela lenta con una segunda petición y un cambio de estado esperando -> un reembolso, sin interbloqueo", escenario_3),
    ]

    def limpiar():
        with app.app_context():
            pedidos = [p.id for p in Pedido.query.filter_by(sede_id=ids["sede"]).all()]
            if pedidos:
                pagos = [p.id for p in Pago.query.filter(Pago.pedido_id.in_(pedidos)).all()]
                if pagos:
                    Auditoria.query.filter(Auditoria.entidad == "pagos", Auditoria.entidad_id.in_(pagos)).delete(
                        synchronize_session=False)
                MovimientoInventario.query.filter(MovimientoInventario.pedido_id.in_(pedidos)).delete(synchronize_session=False)
                Pedido.query.filter(Pedido.id.in_(pedidos)).update({"cupon_id": None}, synchronize_session=False)
                PedidoHistorialEstado.query.filter(PedidoHistorialEstado.pedido_id.in_(pedidos)).delete(synchronize_session=False)
                DetallePedido.query.filter(DetallePedido.pedido_id.in_(pedidos)).delete(synchronize_session=False)
                Pago.query.filter(Pago.pedido_id.in_(pedidos)).delete(synchronize_session=False)
                Pedido.query.filter(Pedido.id.in_(pedidos)).delete(synchronize_session=False)
            MovimientoPuntos.query.filter_by(usuario_id=ids["cliente"]).delete(synchronize_session=False)
            Cupon.query.filter_by(usuario_id=ids["cliente"], catalogo_id=ids["catalogo"]).delete(synchronize_session=False)
            MovimientoInventario.query.filter_by(insumo_id=ids["insumo"]).delete(synchronize_session=False)
            db.session.get(Insumo, ids["insumo"]).stock_actual = STOCK_INICIAL
            db.session.commit()

    fallos_totales = 0
    try:
        for titulo, funcion in escenarios:
            correctas, ejemplo_fallo = 0, None
            for _ in range(REPETICIONES):
                try:
                    bien, detalle = funcion()
                except Exception as error:  # noqa: BLE001
                    bien, detalle = False, f"{type(error).__name__}: {error}"
                if bien:
                    correctas += 1
                elif ejemplo_fallo is None:
                    ejemplo_fallo = detalle
            estado = "OK   " if correctas == REPETICIONES else "FALLO"
            print(f"[{estado}] {titulo}  ({correctas}/{REPETICIONES})", flush=True)
            if correctas != REPETICIONES:
                fallos_totales += 1
                print(f"        primer fallo: {ejemplo_fallo}", flush=True)
    finally:
        limpiar()
        with app.app_context():
            db.session.get(Sede, ids["sede"]).activa = False
            db.session.get(Usuario, ids["cliente"]).activo = False
            db.session.commit()
        print(f"Sede '{NOMBRE_SEDE}' (id={ids['sede']}) limpia y DESACTIVADA.")

    print("RESULTADO:", "TODO OK" if fallos_totales == 0 else f"{fallos_totales} escenario(s) con FALLO")
    return 1 if fallos_totales else 0


if __name__ == "__main__":
    raise SystemExit(main())
