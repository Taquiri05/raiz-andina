"""Concurrencia del pago tardío (V18) contra el MySQL de DESARROLLO.

pytest usa SQLite, que ignora FOR UPDATE: esto es lo que demuestra los bloqueos reales (orden pago -> pedido).

    python scripts/verificar_pago_tardio_concurrente.py

* Reutiliza la sede de nombre FIJO "E2E Sede Reembolso (no usar)" y los datos fijos del script del Paso 21 (categoría,
  producto, insumo con receta, cliente y cupón de catálogo): los crea si faltan, no crea sedes nuevas y deja la sede
  DESACTIVADA y el cliente inactivo al terminar.
* Los pedidos, pagos («dev-…»), cupones, movimientos de stock y auditorías que crea se borran al terminar.
* La pasarela es SIMULADA (selector inyectado): nunca llama a Mercado Pago ni a la red. Solo opera sobre SUS propios
  pedidos (no ejecuta el job completo de expiración, que recorre toda la base).
* Se niega a correr con la configuración de producción. Fija SOCKETIO_MESSAGE_QUEUE="" para no ralentizar los avisos.
* Cada escenario se repite REPETICIONES veces (20 por defecto) con hilos sincronizados por una barrera y una sesión de
  base de datos independiente por hilo. Termina con código distinto de 0 si algo falla.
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
    """Pasarela de reembolso simulada: cuenta las llamadas y puede tardar (`retardo` en segundos)."""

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


class Anulador:
    """Anulación en origen simulada: solo cuenta las llamadas."""

    def __init__(self):
        self.llamadas = 0

    def anular(self, mp_payment_id):
        self.llamadas += 1
        return "anulado"


class SelectorAnulacionFijo:
    def __init__(self, anulador):
        self.anulador = anulador

    def para(self, mp_payment_id):
        return self.anulador


def main() -> int:
    app = _contexto()
    from datetime import time as hora_del_dia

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
    from app.modules.pagos.domain.reembolso import ErrorReembolso
    from app.modules.pagos.reembolso_bootstrap import crear_devolucion_manual
    from app.modules.pagos.bootstrap import crear_confirmador_pago
    from app.modules.pagos.reembolso_bootstrap import crear_procesador_pago_tardio, crear_servicio_reembolsos
    from app.modules.pedidos.application.cancelar_cliente import CredencialesCliente
    from app.modules.pedidos.bootstrap import crear_cancelar_pedido_cliente
    from app.modules.pedidos.domain.errores import ErrorPedidos
    from app.modules.pedidos.infrastructure.cancelacion import _cancelar_si_sigue_vencido
    from app.modules.pedidos.infrastructure.operaciones import cambiar_estado_pedido
    from app.utils.exceptions import ServiceError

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

    # --- contadores de eventos publicados -------------------------------------------------------------------
    cerrojo = threading.Lock()
    nombres = ("pago_reembolsado", "pago_confirmado", "pago_tardio_detectado", "pago_por_devolver")
    contador = {n: 0 for n in nombres}

    def contar(nombre):
        def _al_recibir(datos):
            with cerrojo:
                contador[nombre] += 1
        return _al_recibir

    for nombre in nombres:
        subscribe(nombre, contar(nombre))

    pasarela = PasarelaContada()
    anulador = Anulador()
    app.extensions["selector_reembolso"] = SelectorFijo(pasarela)
    app.extensions["selector_anulacion"] = SelectorAnulacionFijo(anulador)
    app.config["REEMBOLSO_JOB_HOLGURA_S"] = 0

    # --- utilidades -----------------------------------------------------------------------------------------
    def nuevo_pedido(*, estado, estado_pago, pago_estado, vencido=False, confirmado=False, metodo="TARJETA", con_cupon=False):
        """Pedido de la sede fija con un pago ONLINE «dev-…» en el estado indicado."""
        with app.app_context():
            ahora = ahora_columna()
            pedido = Pedido(
                codigo=Pedido.generar_codigo(), sede_id=ids["sede"], usuario_id=ids["cliente"], modalidad="RECOJO",
                estado=estado, estado_pago=estado_pago, subtotal=Decimal("10"), descuento=0, costo_delivery=0,
                total=Decimal("10"), tiempo_estimado_min=15, estado_cambiado_at=ahora,
                created_at=ahora - timedelta(minutes=45 if vencido else 1),
            )
            db.session.add(pedido)
            db.session.flush()
            db.session.add(DetallePedido(pedido_id=pedido.id, producto_id=ids["producto"], nombre_producto="Plato Reembolso",
                                         cantidad=1, precio_unitario=Decimal("10")))
            pago = Pago(pedido_id=pedido.id, metodo=metodo, canal="ONLINE", monto=Decimal("10"), estado=pago_estado,
                        mp_payment_id=f"dev-{uuid.uuid4().hex[:24]}", created_at=ahora - timedelta(minutes=40 if vencido else 1),
                        confirmado_at=ahora if confirmado else None)
            db.session.add(pago)
            if con_cupon:
                cupon = Cupon(codigo=uuid.uuid4().hex[:10].upper(), catalogo_id=ids["catalogo"], usuario_id=ids["cliente"],
                              estado="USADO", vence_at=ahora + timedelta(days=10))
                db.session.add(cupon)
                db.session.flush()
                pedido.cupon_id = cupon.id
            db.session.commit()
            salida = (pedido.id, pago.id, pago.mp_payment_id)
            db.session.remove()
        with cerrojo:
            for clave in contador:
                contador[clave] = 0
        pasarela.llamadas = 0
        return salida

    def observar(pedido_id, pago_id):
        with app.app_context():
            db.session.expire_all()
            pago, pedido = db.session.get(Pago, pago_id), db.session.get(Pedido, pedido_id)
            salida = {
                "pago": pago.estado, "pedido": pedido.estado, "estado_pago": pedido.estado_pago,
                "movimientos_stock": MovimientoInventario.query.filter_by(pedido_id=pedido_id).count(),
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
                    return ("negocio", getattr(error, "codigo", None) or "ServiceError", error.status_code)
                except Exception as error:  # noqa: BLE001 - un interbloqueo u otro fallo debe verse
                    return ("error", f"{type(error).__name__}: {str(error)[:120]}")
                finally:
                    db.session.remove()

        with ThreadPoolExecutor(max_workers=len(tareas)) as ejecutor:
            return list(ejecutor.map(correr, tareas))

    def aprobar(mp_id):
        """Lo mismo que hacen el webhook y la conciliación tras verificar con Mercado Pago."""
        return lambda: crear_confirmador_pago().ejecutar(mp_id, {"exitoso": True})

    def expirar(pedido_id):
        limite = ahora_columna() - timedelta(minutes=30)
        return lambda: _cancelar_si_sigue_vencido(pedido_id, limite)

    def sin_fallos(resultados):
        return not [r for r in resultados if r[0] == "error"]

    # --- escenarios -----------------------------------------------------------------------------------------
    def escenario_1():
        """Expiración contra aprobación simultáneas: gana una y NUNCA queda un estado intermedio."""
        pedido_id, pago_id, mp_id = nuevo_pedido(estado="RECIBIDO", estado_pago="PENDIENTE", pago_estado="PENDIENTE", vencido=True)
        pasarela.retardo = 0.02
        resultados = en_paralelo([(0, expirar(pedido_id)), (0, aprobar(mp_id))])
        obs = observar(pedido_id, pago_id)
        e = obs["eventos"]
        gana_aprobacion = (obs["pedido"] == "RECIBIDO" and obs["estado_pago"] == "CONFIRMADO" and obs["pago"] == "CONFIRMADO"
                           and e["pago_confirmado"] == 1 and e["pago_tardio_detectado"] == 0 and e["pago_reembolsado"] == 0
                           and obs["llamadas_pasarela"] == 0)
        gana_expiracion = (obs["pedido"] == "CANCELADO" and obs["estado_pago"] == "REEMBOLSADO" and obs["pago"] == "REEMBOLSADO"
                           and e["pago_confirmado"] == 0 and e["pago_tardio_detectado"] == 1 and e["pago_reembolsado"] == 1
                           and obs["llamadas_pasarela"] == 1 and obs["movimientos_stock"] == 0)
        return (sin_fallos(resultados) and (gana_aprobacion != gana_expiracion)), (resultados, obs)

    def escenario_2():
        """Aprobación tardía duplicada (webhook x2 + conciliación): un solo reembolso y un solo evento."""
        pedido_id, pago_id, mp_id = nuevo_pedido(estado="CANCELADO", estado_pago="PENDIENTE", pago_estado="PENDIENTE")
        pasarela.retardo = 0.05
        resultados = en_paralelo([(0, aprobar(mp_id)), (0, aprobar(mp_id)), (0, aprobar(mp_id))])
        obs = observar(pedido_id, pago_id)
        e = obs["eventos"]
        valido = (sin_fallos(resultados) and obs["pago"] == "REEMBOLSADO" and obs["pedido"] == "CANCELADO"
                  and obs["estado_pago"] == "REEMBOLSADO" and e["pago_tardio_detectado"] == 1 and e["pago_reembolsado"] == 1
                  and e["pago_confirmado"] == 0 and obs["llamadas_pasarela"] == 1 and obs["movimientos_stock"] == 0)
        return valido, (resultados, obs)

    def escenario_3():
        """Aprobación tardía con la pasarela lenta y el reintento (el job) a la vez: un solo reembolso, sin interbloqueo."""
        pedido_id, pago_id, mp_id = nuevo_pedido(estado="CANCELADO", estado_pago="PENDIENTE", pago_estado="PENDIENTE")
        pasarela.retardo = 1.0 + (hash(pago_id) % 10) / 10  # entre 1,0 y 1,9 s
        inicio = time.monotonic()
        resultados = en_paralelo([
            (0, aprobar(mp_id)),
            (0.5, lambda: crear_procesador_pago_tardio().ejecutar(pago_id)),  # el job procesa este mismo pago
        ])
        demora = round(time.monotonic() - inicio, 2)
        pasarela.retardo = 0.0
        obs = observar(pedido_id, pago_id)
        e = obs["eventos"]
        valido = (sin_fallos(resultados) and obs["pago"] == "REEMBOLSADO" and e["pago_reembolsado"] == 1
                  and obs["llamadas_pasarela"] == 1 and demora < 15 and obs["movimientos_stock"] == 0)
        return valido, (resultados, obs, demora)

    def escenario_4():
        """PATCH de cancelar contra reembolso del administrador contra cancelación del cliente (pedido pagado)."""
        pedido_id, pago_id, _ = nuevo_pedido(estado="RECIBIDO", estado_pago="CONFIRMADO", pago_estado="CONFIRMADO", confirmado=True)
        pasarela.retardo = 0.05
        resultados = en_paralelo([
            (0, lambda: cambiar_estado_pedido(pedido_id, "CANCELADO", None, ids["admin"], "SUPER_ADMIN")),
            (0, lambda: crear_servicio_reembolsos().reembolsar(pago_id, origen="admin", usuario_id=ids["admin"])),
            (0, lambda: crear_cancelar_pedido_cliente().ejecutar(pedido_id, CredencialesCliente(usuario_id=ids["cliente"], rol="CLIENTE"))),
        ])
        obs = observar(pedido_id, pago_id)
        oks = [r for r in resultados if r[0] == "ok"]
        perdedores = [r for r in resultados if r[0] == "negocio" and r[2] in (400, 409, 422)]
        valido = (len(oks) == 1 and len(perdedores) == 2 and sin_fallos(resultados) and obs["pago"] == "REEMBOLSADO"
                  and obs["pedido"] == "CANCELADO" and obs["estado_pago"] == "REEMBOLSADO"
                  and obs["eventos"]["pago_reembolsado"] == 1 and obs["llamadas_pasarela"] == 1)
        return valido, (resultados, obs)

    def escenario_5():
        """V18c: dos devoluciones manuales del admin + cancelación del cliente + cocina a EN_PREPARACION, sobre un pedido
        RECIBIDO pagado con un método NO reembolsable (PagoEfectivo): UNA sola devolución, estado coherente, sin interbloqueo."""
        pedido_id, pago_id, mp_id = nuevo_pedido(estado="RECIBIDO", estado_pago="PENDIENTE", pago_estado="PENDIENTE",
                                                 metodo="PAGOEFECTIVO", con_cupon=True)
        with app.app_context():
            stock_antes = db.session.get(Insumo, ids["insumo"]).stock_actual
            db.session.remove()
        with app.app_context():
            aprobar(mp_id)()  # confirma por el camino real (descuenta stock una vez)
            db.session.remove()
        with app.app_context():
            stock_vendido = db.session.get(Insumo, ids["insumo"]).stock_actual
            db.session.remove()
        pasarela.llamadas = 0
        resultados = en_paralelo([
            (0, lambda: crear_devolucion_manual().ejecutar(pago_id, usuario_id=ids["admin"], sede_alcance=None, motivo="Devuelto en el local")),
            (0, lambda: crear_devolucion_manual().ejecutar(pago_id, usuario_id=ids["admin"], sede_alcance=None, motivo="Devuelto en el local")),
            (0, lambda: crear_cancelar_pedido_cliente().ejecutar(pedido_id, CredencialesCliente(usuario_id=ids["cliente"], rol="CLIENTE"))),
            (0, lambda: cambiar_estado_pedido(pedido_id, "EN_PREPARACION", None, ids["admin"], "SUPER_ADMIN")),
        ])
        obs = observar(pedido_id, pago_id)
        with app.app_context():
            historial = [(h.estado_anterior, h.estado_nuevo) for h in PedidoHistorialEstado.query.filter_by(pedido_id=pedido_id).order_by(PedidoHistorialEstado.id)]
            stock_final = db.session.get(Insumo, ids["insumo"]).stock_actual
            reversiones = MovimientoInventario.query.filter_by(pedido_id=pedido_id, tipo="REVERSION").count()
            cupon = Cupon.query.filter_by(usuario_id=ids["cliente"], catalogo_id=ids["catalogo"]).order_by(Cupon.id.desc()).first()
            cupon_estado = cupon.estado if cupon else None
            db.session.remove()
        oks_devolucion = [r for r in resultados[:2] if r[0] == "ok"]
        desde_recibido = ("RECIBIDO", "CANCELADO") in historial
        cancelaciones = [h for h in historial if h[1] == "CANCELADO"]
        valido = (
            len(oks_devolucion) == 1 and sin_fallos(resultados)
            and resultados[2][0] == "negocio"  # el cliente: 422 por método no reembolsable (o transición inválida)
            and obs["pago"] == "REEMBOLSADO" and obs["pedido"] == "CANCELADO" and obs["estado_pago"] == "REEMBOLSADO"
            and len(cancelaciones) == 1 and reversiones == (1 if desde_recibido else 0)
            and stock_final == (stock_antes if desde_recibido else stock_vendido)
            and cupon_estado == "DISPONIBLE"
            and obs["llamadas_pasarela"] == 0 and obs["eventos"]["pago_reembolsado"] == 0
        )
        return valido, (resultados, obs, historial, str(stock_antes), str(stock_vendido), str(stock_final), reversiones, cupon_estado)

    escenarios = [
        ("1. expiración contra aprobación simultáneas -> gana una, nunca un estado intermedio", escenario_1),
        ("2. aprobación tardía duplicada (webhook x2 + conciliación) -> un solo reembolso y un solo evento", escenario_2),
        ("3. aprobación tardía con pasarela lenta y el job a la vez -> un solo reembolso, sin interbloqueo", escenario_3),
        ("4. PATCH de cancelar contra reembolso del admin contra cancelación del cliente -> UN reembolso, sin interbloqueo", escenario_4),
        ("5. devolución manual x2 + cancelación del cliente + cocina a EN_PREPARACION (PagoEfectivo) -> UNA devolución, sin interbloqueo", escenario_5),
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
