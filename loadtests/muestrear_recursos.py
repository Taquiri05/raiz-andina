"""Muestrea el consumo de los contenedores de carga (`docker stats`) y del generador (esta máquina).

    python loadtests/muestrear_recursos.py --salida <carpeta>/recursos.csv --duracion 120

Formato largo: marca, origen, nombre, cpu_pct, memoria. Orígenes:
  * contenedor: `docker stats` (CPU: 100 % = un núcleo);
  * equipo: CPU total (100 % = todos los núcleos) y memoria usada de la laptop;
  * locust: cada proceso de Locust (100 % = un núcleo). Cerca de 85–90 % el generador está saturado.
Sin `--duracion` corre hasta Ctrl+C. Solo lee métricas; no envía peticiones a la API.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import time
from datetime import datetime
from pathlib import Path

import psutil

PREFIJO = "raiz-andina-carga-"


def contenedores() -> list[tuple[str, str, str]]:
    try:
        salida = subprocess.run(
            ["docker", "stats", "--no-stream", "--format", "{{json .}}"],
            capture_output=True, text=True, encoding="utf-8", timeout=30, check=True,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    filas = []
    for linea in salida.splitlines():
        try:
            dato = json.loads(linea)
        except ValueError:
            continue
        if dato.get("Name", "").startswith(PREFIJO):
            filas.append((dato["Name"], dato.get("CPUPerc", "").rstrip("%"), dato.get("MemUsage", "")))
    return filas


def procesos_locust(conocidos: dict[int, psutil.Process]) -> list[tuple[str, str, str]]:
    filas = []
    for proceso in psutil.process_iter(["pid", "name", "cmdline"]):
        orden = " ".join(proceso.info["cmdline"] or [])
        if proceso.pid == os.getpid() or "locustfile" not in orden:
            continue
        actual = conocidos.setdefault(proceso.pid, proceso)
        try:
            cpu = actual.cpu_percent(None)  # la primera lectura de cada proceso es 0
            memoria = f"{actual.memory_info().rss / 1024 ** 2:.0f}MiB"
        except psutil.Error:
            continue
        papel = "maestro" if "--master" in orden else "worker" if "--worker" in orden else "local"
        filas.append((f"{papel}-{proceso.pid}", f"{cpu:.1f}", memoria))
    return filas


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--salida", required=True, help="Archivo CSV de destino.")
    parser.add_argument("--intervalo", type=float, default=5.0, help="Segundos entre muestras.")
    parser.add_argument("--duracion", type=float, default=0.0, help="Segundos totales (0 = hasta Ctrl+C).")
    opciones = parser.parse_args()

    destino = Path(opciones.salida)
    destino.parent.mkdir(parents=True, exist_ok=True)
    conocidos: dict[int, psutil.Process] = {}
    psutil.cpu_percent(None)
    inicio = time.monotonic()
    with open(destino, "w", newline="", encoding="utf-8") as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow(["marca", "origen", "nombre", "cpu_pct", "memoria"])
        try:
            while not opciones.duracion or time.monotonic() - inicio < opciones.duracion:
                ciclo = time.monotonic()
                marca = datetime.now().astimezone().isoformat(timespec="seconds")
                memoria = psutil.virtual_memory()
                escritor.writerow([marca, "equipo", "laptop", f"{psutil.cpu_percent(None):.1f}",
                                   f"{memoria.used / 1024 ** 3:.2f}GiB de {memoria.total / 1024 ** 3:.2f}GiB"])
                for fila in procesos_locust(conocidos):
                    escritor.writerow([marca, "locust", *fila])
                for fila in contenedores():
                    escritor.writerow([marca, "contenedor", *fila])
                archivo.flush()
                time.sleep(max(opciones.intervalo - (time.monotonic() - ciclo), 0))
        except KeyboardInterrupt:
            pass
    print(f"Muestras guardadas en {destino}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
