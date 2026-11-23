"""Concurrencia de la lista de espera (HU-38) contra el MySQL de DESARROLLO.

pytest usa SQLite, que ignora FOR UPDATE: esto es lo que demuestra los bloqueos reales.

    python scripts/verificar_lista_espera_concurrente.py [--diagnostico]

* --diagnostico: solo REGISTRA (no cambia escenarios, tiempos ni aserciones). En el escenario 3 anota, por
  iteración, lo que hizo cada hilo (instante de llegada y de fin respecto del primero, resultado), el orden de
  llegada y el estado final de las filas de lista_espera. Lo escribe en JSON Lines en el archivo indicado por
  DIAGNOSTICO_SALIDA (por defecto diagnostico_escenario3.jsonl) y muestra por pantalla las iteraciones fallidas.
  Los contactos son teléfonos ficticios del propio script.

* Usa una sede de nombre FIJO ("E2E Sede Concurrencia Lista Espera (no usar)"): la crea si falta,
  la reactiva si existe y la deja DESACTIVADA al terminar. No crea sedes nuevas en cada ejecución.
* Sus mesas, reservas y entradas son propias; al terminar borra las reservas y entradas que creó.
* Se niega a correr con la configuración de producción.
* Cada escenario se repite REPETICIONES veces con hilos sincronizados por una barrera y una sesión
  de base de datos independiente por hilo. Termina con código distinto de 0 si algo falla.
"""
import json
import os
import sys
import time as reloj_de_pared
from concurrent.futures import ThreadPoolExecutor
from datetime import date, time, timedelta
from pathlib import Path
from threading import Barrier

NOMBRE_SEDE = "E2E Sede Concurrencia Lista Espera (no usar)"
REPETICIONES = int(os.getenv("REPETICIONES", "20"))
HILOS_MAX = 8
FECHA = date.today() + timedelta(days=30)
MESAS_PROPIAS = 4
DIAGNOSTICO = "--diagnostico" in sys.argv
SALIDA_DIAGNOSTICO = os.getenv("DIAGNOSTICO_SALIDA", "diagnostico_escenario3.jsonl")
BITACORA: list[dict] = []   # una entrada por iteración del escenario 3 (solo con --diagnostico)


def _contexto():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    config_name = os.getenv("FLASK_ENV", "development")
    if config_name == "production":
        raise SystemExit("Se niega a correr con la configuración de producción (FLASK_ENV=production).")
    # Sin cola de mensajes de Socket.IO ni Redis real: los avisos en vivo no se necesitan aquí y reintentar
    # su publicación haría lenta la prueba.
    os.environ["USE_FAKE_REDIS"] = "1"
    os.environ["SOCKETIO_MESSAGE_QUEUE"] = ""
    from app import create_app

    return create_app(config_name)


def main() -> int:
    app = _contexto()
    from app.extensions import db
    from app.models.lista_espera import ListaEspera
    from app.models.mesa import Mesa
    from app.models.reserva import Reserva
    from app.models.sede import Sede
    from app.modules.lista_espera.bootstrap import crear_servicio_lista_espera
    from app.modules.lista_espera.domain.reglas import ErrorListaEspera
    from app.modules.reservas.bootstrap import crear_servicio_reservas

    # --- preparación de la sede fija -------------------------------------------------------------------
    with app.app_context():
        sede = Sede.query.filter_by(nombre=NOMBRE_SEDE).first()
        if sede is None:
            sede = Sede(
                nombre=NOMBRE_SEDE, direccion="Jr. Concurrencia 1, Ayacucho", telefono=None,
                hora_apertura=time(8, 0), hora_cierre=time(23, 0), activa=True,
            )
            db.session.add(sede)
        sede.activa = True
        sede.hora_apertura, sede.hora_cierre = time(8, 0), time(23, 0)
        db.session.commit()
        sede_id = sede.id
        for numero in range(1, MESAS_PROPIAS + 1):
            if not Mesa.query.filter_by(sede_id=sede_id, numero=numero).first():
                db.session.add(Mesa(sede_id=sede_id, numero=numero, capacidad=6, tipo_ocasion="familiar", activo=True))
        db.session.commit()
        mesas_ids = [m.id for m in Mesa.query.filter_by(sede_id=sede_id).order_by(Mesa.numero).limit(MESAS_PROPIAS)]

    # --- utilidades --------------------------------------------------------------------------------------
    def limpiar():
        with app.app_context():
            ListaEspera.query.filter_by(sede_id=sede_id).delete()
            Reserva.query.filter_by(sede_id=sede_id).delete()
            db.session.commit()

    def usar_mesas(cantidad):
        with app.app_context():
            for indice, mesa_id in enumerate(mesas_ids):
                db.session.get(Mesa, mesa_id).activo = indice < cantidad
            db.session.commit()

    def datos(hora, contacto, **extra):
        base = {"sede_id": sede_id, "fecha": FECHA, "hora": hora, "num_personas": 4, "tipo_ocasion": "familiar",
                "cliente_nombre": "Concurrente", "cliente_contacto": contacto}
        base.update(extra)
        return base

    def reservar(hora, contacto):
        with app.app_context():
            creada = crear_servicio_reservas().crear_reserva(datos(hora, contacto), emitir_token=True)
            db.session.remove()
        return creada

    def inscribir(hora, contacto):
        with app.app_context():
            try:
                return crear_servicio_lista_espera().inscribir(datos(hora, contacto))
            finally:
                db.session.remove()

    def liberar_sin_evento(reserva_ids):
        """Libera la mesa sin pasar por el servicio: no hay evento, el procesamiento lo lanza la prueba."""
        with app.app_context():
            for reserva_id in reserva_ids:
                db.session.get(Reserva, reserva_id).estado = "cancelada"
            db.session.commit()

    def estados():
        with app.app_context():
            filas = ListaEspera.query.filter_by(sede_id=sede_id).order_by(ListaEspera.id).all()
            salida = [(f.id, f.estado) for f in filas]
            db.session.remove()
        return salida

    def en_paralelo(tareas, traza=None):
        """Ejecuta las tareas a la vez (barrera) y devuelve ('ok', valor) o ('error', excepción) de cada una.

        Con `traza` (lista) anota, por hilo, el instante en que pasó la barrera y en que terminó (solo diagnóstico).
        """
        barrera = Barrier(len(tareas))

        def correr(par):
            indice, tarea = par
            llegada = None
            with app.app_context():
                try:
                    barrera.wait(timeout=15)
                    llegada = reloj_de_pared.perf_counter()
                    resultado = ("ok", tarea())
                except ErrorListaEspera as error:
                    resultado = ("lista", error.codigo)
                except Exception as error:  # noqa: BLE001 - un deadlock u otro fallo debe verse
                    resultado = ("error", f"{type(error).__name__}: {error}")
                finally:
                    db.session.remove()
            if traza is not None:
                traza.append({"hilo": indice, "llegada": llegada, "fin": reloj_de_pared.perf_counter(),
                              "resultado": resultado[1] if resultado[0] != "ok" else "creada",
                              "tipo": resultado[0]})
            return resultado

        with ThreadPoolExecutor(max_workers=len(tareas)) as ejecutor:
            return list(ejecutor.map(correr, enumerate(tareas)))

    def filas_de_lista():
        """Estado real de las filas de lista_espera de la sede (solo diagnóstico)."""
        with app.app_context():
            filas = ListaEspera.query.filter_by(sede_id=sede_id).order_by(ListaEspera.id).all()
            salida = [{"id": f.id, "contacto": f.cliente_contacto, "estado": f.estado, "fecha": str(f.fecha),
                       "hora": str(f.hora), "created_at": str(f.created_at)} for f in filas]
            db.session.remove()
        return salida

    def resumir_traza(traza):
        """Instantes relativos (ms) al primer hilo que pasó la barrera, y orden de llegada."""
        llegadas = [h["llegada"] for h in traza if h["llegada"] is not None]
        base = min(llegadas) if llegadas else 0
        hilos = [{"hilo": h["hilo"], "tipo": h["tipo"], "resultado": h["resultado"],
                  "llegada_ms": None if h["llegada"] is None else round((h["llegada"] - base) * 1000, 2),
                  "fin_ms": None if h["llegada"] is None else round((h["fin"] - base) * 1000, 2)} for h in traza]
        hilos.sort(key=lambda h: (h["llegada_ms"] is None, h["llegada_ms"] or 0))
        return hilos

    def procesar():
        return crear_servicio_lista_espera().procesar_liberacion(sede_id, FECHA)

    # --- escenarios ---------------------------------------------------------------------------------------
    def escenario_1():
        """Una mesa liberada, dos entradas y dos procesamientos a la vez: UNA notificada (la primera)."""
        limpiar(); usar_mesas(1)
        r = reservar(time(19, 0), "987000001")
        e1 = inscribir(time(19, 0), "911000001")["id"]
        e2 = inscribir(time(19, 0), "911000002")["id"]
        liberar_sin_evento([r["id"]])
        resultados = en_paralelo([procesar, procesar])
        malos = [x for x in resultados if x[0] == "error"]
        return (not malos and estados() == [(e1, "NOTIFICADO"), (e2, "ESPERANDO")]), (resultados, estados())

    def escenario_2():
        """Dos mesas liberadas y tres entradas: exactamente dos NOTIFICADO."""
        limpiar(); usar_mesas(2)
        rs = [reservar(time(19, 0), "987000001"), reservar(time(19, 0), "987000002")]
        es = [inscribir(time(19, 0), f"91100000{i}")["id"] for i in (1, 2, 3)]
        liberar_sin_evento([x["id"] for x in rs])
        resultados = en_paralelo([procesar, procesar, procesar])
        malos = [x for x in resultados if x[0] == "error"]
        return (not malos and estados() == [(es[0], "NOTIFICADO"), (es[1], "NOTIFICADO"), (es[2], "ESPERANDO")]), (resultados, estados())

    def escenario_3():
        """Inscripciones simultáneas de la misma identidad: nunca más de un duplicado ni del límite."""
        from app.models.parametro import Parametro

        limpiar(); usar_mesas(1)
        horas = [time(h, 0) for h in (11, 13, 15, 17, 19, 21)]
        for hora in horas:
            reservar(hora, "987000001")
        with app.app_context():
            maximo = int(Parametro.get_valor("lista_espera_max_activas", "3"))
            db.session.remove()
        traza_a = [] if DIAGNOSTICO else None
        traza_b = [] if DIAGNOSTICO else None
        # a) misma sede, fecha y hora: una sola entra, las demás son duplicadas
        a = en_paralelo([lambda: inscribir(time(19, 0), "911000001") for _ in range(HILOS_MAX)], traza_a)
        filas_a = filas_de_lista() if DIAGNOSTICO else None
        creadas_a = sum(1 for x in a if x[0] == "ok")
        duplicadas_a = sum(1 for x in a if x == ("lista", "LISTA_ESPERA_DUPLICADA"))
        _borrar_entradas()
        # b) horas distintas, misma identidad: nunca más que el límite
        b = en_paralelo([(lambda h=h: inscribir(h, "911000002")) for h in horas], traza_b)
        filas_b = filas_de_lista() if DIAGNOSTICO else None
        creadas_b = sum(1 for x in b if x[0] == "ok")
        limites_b = sum(1 for x in b if x == ("lista", "LIMITE_LISTA_ESPERA"))
        errores = [x for x in a + b if x[0] == "error"]
        ok_a = creadas_a == 1 and duplicadas_a == HILOS_MAX - 1
        ok_b = creadas_b == maximo and limites_b == len(horas) - maximo
        if DIAGNOSTICO:
            activas_b = [f for f in filas_b if f["estado"] in ("ESPERANDO", "NOTIFICADO") and f["contacto"] == "911000002"]
            violaciones = []
            if len(filas_a) > 1:
                violaciones.append(f"fase a: {len(filas_a)} filas para la misma sede/fecha/hora/identidad")
            if len(activas_b) > maximo:
                violaciones.append(f"fase b: {len(activas_b)} entradas activas (límite {maximo})")
            BITACORA.append({
                "iteracion": len(BITACORA) + 1, "ok": bool(ok_a and ok_b and not errores), "maximo": maximo,
                "fase_a": {"creadas": creadas_a, "duplicadas": duplicadas_a, "hilos": resumir_traza(traza_a), "filas": filas_a},
                "fase_b": {"creadas": creadas_b, "limites": limites_b, "hilos": resumir_traza(traza_b), "filas": filas_b},
                "violaciones_de_regla": violaciones,
            })
        return (ok_a and ok_b and not errores), ({"a": (creadas_a, duplicadas_a), "b": (creadas_b, limites_b, maximo), "b_detalle": b}, errores)

    def _borrar_entradas():
        with app.app_context():
            ListaEspera.query.filter_by(sede_id=sede_id).delete()
            db.session.commit()

    def escenario_4():
        """Inscripción concurrente con la cancelación que libera la mesa: la entrada no se pierde."""
        from app.modules.reservas.domain.acceso import CredencialReserva

        limpiar(); usar_mesas(1)
        r = reservar(time(19, 0), "987000001")

        def cancelar():
            crear_servicio_reservas().cancelar_reserva(
                r["codigo_confirmacion"], CredencialReserva(token=r["token_seguimiento"])
            )

        resultados = en_paralelo([cancelar, lambda: inscribir(time(19, 0), "911000001")])
        fallos = [x for x in resultados if x[0] == "error"]
        filas = estados()
        inscripcion = resultados[1]
        if inscripcion[0] == "ok":
            valido = [e for _, e in filas] == ["NOTIFICADO"]        # entró antes de liberar: debe quedar avisada
        else:
            valido = inscripcion == ("lista", "HAY_DISPONIBILIDAD") and filas == []   # llegó con la mesa ya libre
        return (not fallos and valido), (resultados, filas)

    def escenario_5():
        """Franjas distintas (13:00 y 20:00), una mesa libre en cada una: se notifican las dos."""
        limpiar(); usar_mesas(1)
        r13, r20 = reservar(time(13, 0), "987000001"), reservar(time(20, 0), "987000002")
        e13 = inscribir(time(13, 0), "911000001")["id"]
        e20 = inscribir(time(20, 0), "911000002")["id"]
        liberar_sin_evento([r13["id"], r20["id"]])
        resultados = en_paralelo([procesar, procesar])
        malos = [x for x in resultados if x[0] == "error"]
        return (not malos and estados() == [(e13, "NOTIFICADO"), (e20, "NOTIFICADO")]), (resultados, estados())

    def escenario_6():
        """Reservar la persona avisada (CONVERTIDA) a la vez que un procesamiento: sin deadlock ni inconsistencia."""
        limpiar(); usar_mesas(1)
        r = reservar(time(19, 0), "987000001")
        e1 = inscribir(time(19, 0), "911000001")["id"]
        e2 = inscribir(time(19, 0), "911000002")["id"]
        liberar_sin_evento([r["id"]])
        procesar_y_esperar = en_paralelo([procesar])
        if procesar_y_esperar[0][0] == "error" or estados()[0] != (e1, "NOTIFICADO"):
            return False, (procesar_y_esperar, estados())
        inicio = reloj_de_pared.monotonic()
        resultados = en_paralelo([
            lambda: crear_servicio_reservas().crear_reserva(datos(time(19, 0), "911000001"), emitir_token=True),
            procesar,
        ])
        demora = reloj_de_pared.monotonic() - inicio
        fallos = [x for x in resultados if x[0] == "error"]
        with app.app_context():
            reservas_activas = Reserva.query.filter(Reserva.sede_id == sede_id, Reserva.estado != "cancelada").count()
            db.session.remove()
        valido = estados() == [(e1, "CONVERTIDA"), (e2, "ESPERANDO")] and reservas_activas == 1 and demora < 20
        return (not fallos and valido), (resultados, estados(), reservas_activas, round(demora, 2))

    escenarios = [
        ("1. una mesa liberada, dos entradas, dos procesamientos -> UNA notificada (FIFO)", escenario_1),
        ("2. dos mesas liberadas, tres entradas -> exactamente DOS notificadas", escenario_2),
        ("3. inscripciones simultáneas de la misma identidad -> sin pasar duplicado ni límite", escenario_3),
        ("4. inscripción concurrente con la liberación -> la entrada no se pierde", escenario_4),
        ("5. franjas distintas del mismo día (13:00 y 20:00) -> se notifican las dos", escenario_5),
        ("6. reservar la persona avisada (CONVERTIDA) a la vez que un procesamiento -> sin deadlock", escenario_6),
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
            print(f"[{estado}] {titulo}  ({correctas}/{REPETICIONES})")
            if correctas != REPETICIONES:
                fallos_totales += 1
                print(f"        primer fallo: {ejemplo_fallo}")
    finally:
        if DIAGNOSTICO:
            with open(SALIDA_DIAGNOSTICO, "w", encoding="utf-8") as archivo:
                for registro in BITACORA:
                    archivo.write(json.dumps(registro, ensure_ascii=False) + "\n")
            malas = [r for r in BITACORA if not r["ok"]]
            print(f"[diagnóstico] escenario 3: {len(BITACORA)} iteraciones, {len(malas)} fallidas -> {SALIDA_DIAGNOSTICO}")
            for registro in malas:
                print("[diagnóstico] FALLO", json.dumps(registro, ensure_ascii=False))
        limpiar()
        with app.app_context():
            sede = db.session.get(Sede, sede_id)
            sede.activa = False
            db.session.commit()
        print(f"Sede '{NOMBRE_SEDE}' (id={sede_id}) limpia y DESACTIVADA.")

    print("RESULTADO:", "TODO OK" if fallos_totales == 0 else f"{fallos_totales} escenario(s) con FALLO")
    return 1 if fallos_totales else 0


if __name__ == "__main__":
    raise SystemExit(main())
