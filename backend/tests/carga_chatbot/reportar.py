"""Resume los artefactos originales de ejecuciones k6 del laboratorio."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import json
from pathlib import Path


RUTAS_NEGOCIO = {
    "carta", "disponibilidad", "crear_reserva_aislada", "pedido_aislado", "pago_simulado",
}


def leer(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def percentil(datos, fraccion):
    if not datos:
        return None
    ordenados = sorted(datos)
    indice = (len(datos) - 1) * fraccion
    inferior = int(indice)
    superior = min(inferior + 1, len(datos) - 1)
    return round(ordenados[inferior] + (ordenados[superior] - ordenados[inferior]) * (indice - inferior), 2)


def extraer(carpeta):
    config = leer(carpeta / "configuracion.json")
    estado = leer(carpeta / "estado.json")
    resumen = carpeta / "resumen.json"
    metricas = leer(resumen).get("metrics", {}) if resumen.exists() else {}
    datos = leer(carpeta / "recursos.json")
    sim = carpeta / "simulador-final.json"
    simulador = leer(sim) if sim.exists() else {}
    http = Counter()
    tiempo_chat = defaultdict(list)
    negocio = defaultdict(lambda: {"latencia": [], "http": Counter()})
    archivo = carpeta / "metricas.json.gz"
    if archivo.exists():
        try:
            with gzip.open(archivo, "rt", encoding="utf-8") as raw:
                for linea in raw:
                    fila = json.loads(linea)
                    if fila["type"] != "Point":
                        continue
                    tags = fila["data"].get("tags", {})
                    ruta = tags.get("name")
                    if fila["metric"] == "http_reqs":
                        http[tags.get("status")] += 1
                        if ruta in RUTAS_NEGOCIO:
                            negocio[tags.get("scenario"), ruta]["http"][tags.get("status")] += 1
                    if fila["metric"] == "http_req_duration":
                        if ruta in RUTAS_NEGOCIO:
                            negocio[tags.get("scenario"), ruta]["latencia"].append(fila["data"]["value"])
                        elif ruta == "chatbot":
                            tiempo_chat[tags.get("status")].append(fila["data"]["value"])
        except (EOFError, json.JSONDecodeError):
            # Un aborto por recursos puede dejar la última línea sin cerrar.
            pass

    def valor(nombre, campo, defecto=None):
        return metricas.get(nombre, {}).get("values", {}).get(campo, defecto)

    fallas = [
        nombre for nombre, metrica in metricas.items()
        if any(not regla.get("ok", False) for regla in metrica.get("thresholds", {}).values())
    ]
    cpu = [m["cpu_host_pct"] for m in datos if m["cpu_host_pct"] is not None]
    memoria = [m["memoria_libre_mb"] for m in datos if m["memoria_libre_mb"] is not None]
    pids_back = set(estado.get("replicas_pids", []))
    picos_memoria = {}
    for m in datos:
        for clave, proceso in m.items():
            if clave.startswith("pid_"):
                pid = int(clave.split("_")[1])
                picos_memoria[pid] = max(picos_memoria.get(pid, 0), proceso["memoria_bytes"])
    picos_back = [mem for pid, mem in picos_memoria.items() if pid in pids_back]
    picos_motor = [mem for pid, mem in picos_memoria.items() if pid not in pids_back]

    fila = dict(
        corrida=carpeta.name, perfil=config["perfil"], ip=config["modo_ip"],
        vus_chat_configurados=(2 if config["perfil"] in ("normal", "replicas") else config["vus_configurados"]),
        vus_motor_max=valor("vus", "max"),
        segundos_real=round(leer(resumen).get("state", {}).get("testRunDurationMs", 0) / 1000, 2)
        if resumen.exists() else None,
        solicitudes=valor("http_reqs", "count", sum(http.values())), rps=valor("http_reqs", "rate"),
        p50_chat=valor("chat_latencia", "p(50)"), p95_chat=valor("chat_latencia", "p(95)"),
        p99_chat=valor("chat_latencia", "p(99)"),
        p50_chat_200=percentil(tiempo_chat["200"],.50), p95_chat_200=percentil(tiempo_chat["200"],.95),
        p99_chat_200=percentil(tiempo_chat["200"],.99), p95_chat_429=percentil(tiempo_chat["429"],.95),
        http_200=http["200"], http_201=http["201"],
        http_429=http["429"], http_503=http["503"], http_sin_respuesta=http["0"],
        admitidas=valor("chat_admitidas", "count", 0), esperados_429=valor("chat_429_esperadas", "count", 0),
        esperados_503=valor("chat_503_fallo_simulado", "count", 0),
        inesperados_chat=valor("chat_errores_inesperados", "passes", 0),
        iteraciones_descartadas=valor("dropped_iterations", "count", 0),
        cupos_pico=valor("cupos_redis", "max"), groq_llamadas=simulador.get("llamadas"),
        groq_pico=simulador.get("pico"), circuito_recuperado=valor("groq_recuperacion", "rate"),
        cpu_host_pico=max(cpu, default=None), memoria_libre_min_mb=min(memoria, default=None),
        memoria_lanzadores_python_pico_mb=round(max(picos_back) / 2**20, 2) if picos_back else None,
        memoria_k6_pico_mb=round(max(picos_motor) / 2**20, 2) if picos_motor else None,
        redis_ops_pico=valor("redis_operaciones_segundo", "max"),
        redis_memoria_pico=valor("redis_memoria_bytes", "max"),
        redis_rechazos=valor("redis_conexiones_rechazadas", "max"),
        sqlite_sentencias_pico_por_replica=valor("sqlite_consultas_acumuladas", "max"),
        sqlite_ms_pico_por_replica=valor("sqlite_ms_acumulados", "max"),
        codigo=estado["codigo"], umbrales_incumplidos=", ".join(fallas), motivo=estado["motivo"],
    )
    detalle = []
    for (fase, ruta), medida in sorted(negocio.items()):
        t = medida["latencia"]
        estados = medida["http"]
        correcto = "200" if ruta in ("carta","disponibilidad") else "201"
        detalle.append(dict(corrida=carpeta.name, fase=fase, ruta=ruta, total=sum(estados.values()),
                            exito=estados[correcto], p50=percentil(t,.5), p95=percentil(t,.95),
                            p99=percentil(t,.99), codigos=json.dumps(dict(estados), sort_keys=True)))
    return fila, detalle


def guardar_csv(path, datos):
    if not datos:
        return
    with path.open("w", encoding="utf-8-sig", newline="") as salida:
        escritor = csv.DictWriter(salida, list(datos[0]))
        escritor.writeheader()
        escritor.writerows(datos)


def graficos(destino, filas, negocio):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family":"DejaVu Sans","axes.spines.top":False,"axes.spines.right":False})
    niveles = [f for f in filas if f["perfil"]=="nivel"]
    if niveles:
        fig, ejes = plt.subplots(1, 3, figsize=(15,4.5), layout="constrained")
        for ip, color in (("fija","#ad471f"),("distribuida","#176f60")):
            grupo = sorted((f for f in niveles if f["ip"]==ip),key=lambda f:f["vus_chat_configurados"])
            if not grupo:
                continue
            x = [f["vus_chat_configurados"] for f in grupo]
            ejes[0].plot(x,[f["rps"] for f in grupo],marker="o",label=ip,color=color)
            ejes[1].plot(x,[f["admitidas"] for f in grupo],marker="o",color=color,label=f"{ip} · admitidas")
            ejes[1].plot(x,[f["esperados_429"] for f in grupo],marker="s",linestyle="--",color=color,label=f"{ip} · HTTP 429")
            ejes[2].plot(x,[f["p95_chat_200"] for f in grupo],marker="o",color=color,label=f"{ip} · HTTP 200")
            ejes[2].plot(x,[f["p95_chat_429"] for f in grupo],marker="s",linestyle="--",color=color,label=f"{ip} · HTTP 429")
        for eje, titulo, unidad in zip(ejes,("Tráfico total del laboratorio","Admisión y protección","Latencia por respuesta"),("Solicitudes/s","Solicitudes","p95 (ms)")):
            eje.set(xscale="log",title=titulo,xlabel="VU de chatbot configurados",ylabel=unidad)
            eje.grid(alpha=.22)
            eje.legend()
        fig.savefig(destino / "carga.svg")
        plt.close(fig)
    datos = [f for f in negocio if f["fase"] in ("antes","durante","despues")]
    if datos:
        fig, eje = plt.subplots(figsize=(10,4.6),layout="constrained")
        fases = ("antes","durante","despues")
        nombre = datos[0]["corrida"]
        for ruta in sorted(RUTAS_NEGOCIO):
            por_fase = {d["fase"]:d["p95"] for d in datos if d["ruta"]==ruta and d["corrida"]==nombre}
            eje.plot(fases,[por_fase.get(f) for f in fases],marker="o",label=ruta.replace("_"," "))
        eje.set(ylabel="p95 (ms)",title=f"Continuidad transaccional · {nombre}")
        eje.grid(alpha=.22)
        eje.legend()
        fig.savefig(destino / "continuidad.svg")
        plt.close(fig)

    fallos = sorted((f for f in filas if f["perfil"]=="fallo"),key=lambda f:f["corrida"])
    if fallos:
        nombres = [f["corrida"].removeprefix("fallo-") for f in fallos]
        fig, ejes = plt.subplots(1, 2, figsize=(13,4.6), layout="constrained")
        pila = [0]*len(fallos)
        for clave, etiqueta, color in (("admitidas","HTTP 200","#176f60"),
                                      ("esperados_429","HTTP 429 esperado","#c79336"),
                                      ("esperados_503","HTTP 503 simulado","#ad471f"),
                                      ("inesperados_chat","Otros","#6e547b")):
            valores = [f[clave] for f in fallos]
            ejes[0].bar(nombres,valores,bottom=pila,label=etiqueta,color=color)
            pila = [a+b for a,b in zip(pila,valores)]
        ejes[0].set(title="Respuesta pública durante el ensayo",ylabel="Turnos")
        ejes[0].legend()
        ejes[1].bar(nombres,[f["groq_llamadas"] or 0 for f in fallos],color="#406993")
        ejes[1].set(title="Trabajo del proveedor simulado",ylabel="Peticiones HTTP")
        for eje in ejes:
            eje.tick_params(axis="x",rotation=24)
            eje.grid(axis="y",alpha=.2)
        fig.savefig(destino / "resiliencia.svg")
        plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("carpeta",type=Path)
    args = parser.parse_args()
    filas, operaciones = [], []
    for carpeta in sorted(args.carpeta.iterdir()):
        if carpeta.is_dir() and (carpeta/"estado.json").exists():
            fila, detalle = extraer(carpeta)
            filas.append(fila)
            operaciones.extend(detalle)
    guardar_csv(args.carpeta/"resultados.csv",filas)
    guardar_csv(args.carpeta/"continuidad.csv",operaciones)
    graficos(args.carpeta,filas,operaciones)
    for fila in filas:
        print(fila["corrida"],fila["codigo"],fila["solicitudes"],fila["umbrales_incumplidos"])


if __name__ == "__main__":
    main()
