"""Concurrencia del menú incremento (Paso 26: HU-14, HU-15, HU-16) contra el MySQL de DESARROLLO.

pytest usa SQLite, que no reproduce las carreras reales de MySQL: esto prueba las claves únicas de verdad.

    python scripts/verificar_menu_concurrente.py

* Reutiliza la sede de nombre FIJO "E2E Sede Reembolso (no usar)" (la crea si falta, la reactiva si existe y la deja
  DESACTIVADA al terminar; no crea sedes nuevas) y su categoría fija. Crea, una sola vez, dos productos fijos
  ("Plato Menu Concurrente A" y "B"), un cliente fijo (menu.concurrente@example.com) y UN pedido ENTREGADO de ese
  cliente con el producto A, que se REUTILIZA en las ejecuciones siguientes (no se acumulan pedidos).
* Al terminar borra las filas que cada escenario crea (calificaciones, favoritos, recomendados) y deja el cliente
  DESACTIVADO (activo = false), nunca borrado: tiene calificaciones y la FK a usuarios es RESTRICT.
* Se niega a correr con la configuración de producción. Fija SOCKETIO_MESSAGE_QUEUE="" para no ralentizar nada con un
  Redis inexistente.
* Cada escenario se repite REPETICIONES veces (20 por defecto) con hilos sincronizados por una barrera y una sesión de
  base de datos independiente por hilo. Termina con código distinto de 0 si algo falla.
"""
import os
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import time as hora_del_dia
from decimal import Decimal
from pathlib import Path
from threading import Barrier

NOMBRE_SEDE = "E2E Sede Reembolso (no usar)"
NOMBRE_CATEGORIA = "E2E Reembolso (no usar)"
EMAIL_CLIENTE = "menu.concurrente@example.com"
PRODUCTO_A, PRODUCTO_B = "Plato Menu Concurrente A", "Plato Menu Concurrente B"
REPETICIONES = int(os.getenv("REPETICIONES", "20"))


def _contexto():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    config_name = os.getenv("FLASK_ENV", "development")
    if config_name == "production":
        raise SystemExit("Se niega a correr con la configuración de producción (FLASK_ENV=production).")
    os.environ["USE_FAKE_REDIS"] = "1"
    os.environ["SOCKETIO_MESSAGE_QUEUE"] = ""
    from app import create_app

    return create_app(config_name)


def main() -> int:
    app = _contexto()
    from app.core.domain.tiempo import ahora_columna
    from app.extensions import db
    from app.models.auditoria import Auditoria
    from app.models.calificacion import Calificacion
    from app.models.categoria import Categoria
    from app.models.detalle_pedido import DetallePedido
    from app.models.favorito import Favorito
    from app.models.pedido import Pedido
    from app.models.producto import Producto
    from app.models.recomendacion_dia import RecomendacionDia
    from app.models.sede import Sede
    from app.models.usuario import Usuario
    from app.modules.menu.bootstrap import crear_gestion_destacados, crear_gestion_opiniones
    from app.modules.menu.domain.destacados import ErrorDestacados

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
        categoria = Categoria.query.filter_by(sede_id=sede.id, nombre=NOMBRE_CATEGORIA).first()
        if categoria is None:
            categoria = Categoria(sede_id=sede.id, nombre=NOMBRE_CATEGORIA, descripcion="Datos del script de concurrencia", orden=999, activo=True)
            db.session.add(categoria)
            db.session.commit()
        for clave, nombre in (("a", PRODUCTO_A), ("b", PRODUCTO_B)):
            producto = Producto.query.filter_by(sede_id=sede.id, nombre=nombre).first()
            if producto is None:
                producto = Producto(sede_id=sede.id, nombre=nombre, descripcion="Prueba", precio=Decimal("10"), activo=True,
                                    categoria_id=categoria.id)
                db.session.add(producto)
                db.session.commit()
            producto.activo = True
            db.session.commit()
            ids[clave] = producto.id
        cliente = Usuario.query.filter_by(email=EMAIL_CLIENTE).first()
        if cliente is None:
            cliente = Usuario(nombre="Cliente Menu Concurrente", email=EMAIL_CLIENTE, rol="CLIENTE", activo=True)
            cliente.set_password("Menu-" + uuid.uuid4().hex)  # contraseña aleatoria que nadie conoce
            db.session.add(cliente)
        cliente.activo = True
        db.session.commit()
        ids["cliente"] = cliente.id
        admin = Usuario.query.filter_by(rol="SUPER_ADMIN").first()
        ids["admin"] = admin.id if admin else None
        # UN pedido ENTREGADO del cliente con el producto A, reutilizado entre ejecuciones.
        existe = (
            db.session.query(Pedido.id).join(DetallePedido, DetallePedido.pedido_id == Pedido.id)
            .filter(Pedido.usuario_id == cliente.id, Pedido.sede_id == sede.id, Pedido.estado == "ENTREGADO",
                    DetallePedido.producto_id == ids["a"]).first()
        )
        if existe is None:
            ahora = ahora_columna()
            pedido = Pedido(codigo=Pedido.generar_codigo(), sede_id=sede.id, usuario_id=cliente.id, modalidad="RECOJO",
                            estado="ENTREGADO", estado_pago="CONFIRMADO", subtotal=Decimal("10"), descuento=0,
                            costo_delivery=0, total=Decimal("10"), tiempo_estimado_min=15, estado_cambiado_at=ahora)
            db.session.add(pedido)
            db.session.flush()
            db.session.add(DetallePedido(pedido_id=pedido.id, producto_id=ids["a"], nombre_producto=PRODUCTO_A,
                                         cantidad=1, precio_unitario=Decimal("10")))
            db.session.commit()
        db.session.remove()

    def en_paralelo(tareas):
        barrera = Barrier(len(tareas))

        def correr(tarea):
            with app.app_context():
                try:
                    barrera.wait(timeout=30)
                    return ("ok", tarea())
                except ErrorDestacados as error:
                    return ("negocio", error.codigo, error.status_code)
                except Exception as error:  # noqa: BLE001 - un interbloqueo, un 500 o una clave duplicada deben verse
                    return ("error", f"{type(error).__name__}: {str(error)[:140]}")
                finally:
                    db.session.remove()

        with ThreadPoolExecutor(max_workers=len(tareas)) as ejecutor:
            return list(ejecutor.map(correr, tareas))

    def sin_fallos(resultados):
        return not [r for r in resultados if r[0] == "error"]

    def limpiar_filas():
        with app.app_context():
            Calificacion.query.filter_by(usuario_id=ids["cliente"]).delete(synchronize_session=False)
            Favorito.query.filter_by(usuario_id=ids["cliente"]).delete(synchronize_session=False)
            RecomendacionDia.query.filter_by(sede_id=ids["sede"]).delete(synchronize_session=False)
            db.session.commit()
            db.session.remove()

    # --- escenarios ------------------------------------------------------------------------------------------
    def escenario_1():
        """Dos calificaciones simultáneas del mismo usuario y producto: una sola fila, valor de los enviados, sin 500."""
        limpiar_filas()
        cal = lambda e: (lambda: crear_gestion_opiniones().calificar(ids["cliente"], ids["a"], e))
        resultados = en_paralelo([cal(2), cal(5)])
        with app.app_context():
            filas = Calificacion.query.filter_by(usuario_id=ids["cliente"], producto_id=ids["a"]).all()
            finales = [f.estrellas for f in filas]
            db.session.remove()
        valido = (sin_fallos(resultados) and all(r[0] == "ok" for r in resultados)
                  and len(finales) == 1 and finales[0] in (2, 5))
        return valido, (resultados, finales)

    def escenario_2():
        """Dos recomendados simultáneos de la misma sede y día: una sola fila, gana uno, sin 500."""
        limpiar_filas()
        elegir = lambda clave: (lambda: crear_gestion_destacados().elegir_recomendado(
            ids[clave], sede_alcance=None, sede_pedida=ids["sede"], actor_id=ids["admin"]))
        resultados = en_paralelo([elegir("a"), elegir("b")])
        with app.app_context():
            filas = RecomendacionDia.query.filter_by(sede_id=ids["sede"]).all()
            finales = [f.producto_id for f in filas]
            db.session.remove()
        valido = (sin_fallos(resultados) and all(r[0] == "ok" for r in resultados)
                  and len(finales) == 1 and finales[0] in (ids["a"], ids["b"]))
        return valido, (resultados, finales)

    contador_favoritos = {"n": 0}

    def escenario_3():
        """Favoritos PUT/DELETE simultáneos del mismo par: estado final coherente, sin 500 ni filas duplicadas."""
        limpiar_filas()
        contador_favoritos["n"] += 1
        if contador_favoritos["n"] % 2 == 0:  # la mitad de las repeticiones empieza con el favorito ya marcado
            with app.app_context():
                crear_gestion_opiniones().marcar_favorito(ids["cliente"], ids["a"])
                db.session.remove()
        poner = lambda: crear_gestion_opiniones().marcar_favorito(ids["cliente"], ids["a"])
        quitar = lambda: crear_gestion_opiniones().quitar_favorito(ids["cliente"], ids["a"])
        resultados = en_paralelo([poner, quitar, poner, quitar])
        with app.app_context():
            cantidad = Favorito.query.filter_by(usuario_id=ids["cliente"], producto_id=ids["a"]).count()
            db.session.remove()
        valido = sin_fallos(resultados) and all(r[0] == "ok" for r in resultados) and cantidad in (0, 1)
        return valido, (resultados, cantidad)

    escenarios = [
        ("1. dos calificaciones simultáneas del mismo usuario y producto -> una fila, valor de los enviados, sin 500", escenario_1),
        ("2. dos recomendados simultáneos de la misma sede y día -> una fila, gana uno, sin 500", escenario_2),
        ("3. favoritos PUT/DELETE simultáneos del mismo par -> estado coherente, sin 500 ni duplicados", escenario_3),
    ]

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
        limpiar_filas()
        with app.app_context():
            # Auditorías de este script (recomendados del día de la sede fija).
            Auditoria.query.filter(Auditoria.entidad == "recomendaciones_dia", Auditoria.sede_id == ids["sede"]).delete(
                synchronize_session=False)
            db.session.get(Sede, ids["sede"]).activa = False
            db.session.get(Usuario, ids["cliente"]).activo = False  # DESACTIVADO, nunca borrado (FK RESTRICT)
            db.session.commit()
        print(f"Sede '{NOMBRE_SEDE}' (id={ids['sede']}) limpia y DESACTIVADA; cliente de prueba DESACTIVADO.")

    print("RESULTADO:", "TODO OK" if fallos_totales == 0 else f"{fallos_totales} escenario(s) con FALLO")
    return 1 if fallos_totales else 0


if __name__ == "__main__":
    raise SystemExit(main())
