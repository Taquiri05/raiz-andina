"""Verificaciones de una corrida de carga: aciertos de caché y «201 frente a filas creadas».

Desde la raíz del repositorio:

    # antes y después de la corrida (inicia sesión como administrador con LOADTEST_ADMIN_EMAIL / LOADTEST_ADMIN_PASSWORD)
    python loadtests/verificar_corrida.py cache --salida <carpeta>/cache_antes.json
    python loadtests/verificar_corrida.py cache --salida <carpeta>/cache_despues.json
    # al terminar
    python loadtests/verificar_corrida.py resumen --carpeta <carpeta> --corrida <etiqueta>

`resumen` escribe `verificacion.md`. Consulta MySQL dentro del contenedor de carga: la contraseña no sale de él ni se
imprime. Antes de iniciar sesión se exige que `/api/health` informe `raiz_andina_e2e`; la consulta SQL exige además
que `SELECT DATABASE()` devuelva ese nombre.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import requests

BASE_E2E = "raiz_andina_e2e"
RAIZ = Path(__file__).resolve().parents[1]
COMPOSE = [
    "docker", "compose", "-p", "raiz-andina-carga", "--env-file", "loadtests/.env",
    "-f", "docker-compose.yml", "-f", "loadtests/docker-compose.carga.yml",
]


class VerificacionNoPermitida(RuntimeError):
    pass


def exigir_api(host: str) -> None:
    respuesta = requests.get(f"{host}/api/health", timeout=10, allow_redirects=False)
    if respuesta.status_code != 200 or respuesta.json().get("database") != BASE_E2E:
        raise VerificacionNoPermitida(f"GET /api/health no informa database={BASE_E2E!r}; no se inicia sesión.")


def guardar_cache(host: str, salida: Path) -> None:
    exigir_api(host)
    email, clave = os.getenv("LOADTEST_ADMIN_EMAIL"), os.getenv("LOADTEST_ADMIN_PASSWORD")
    if not email or not clave:
        raise VerificacionNoPermitida("Faltan LOADTEST_ADMIN_EMAIL y LOADTEST_ADMIN_PASSWORD.")
    login = requests.post(f"{host}/api/auth/login", json={"email": email, "password": clave}, timeout=10)
    if login.status_code != 200:
        raise VerificacionNoPermitida(f"El login de administrador respondió {login.status_code}.")
    metricas = requests.get(
        f"{host}/api/carta/cache-metricas",
        headers={"Authorization": f"Bearer {login.json()['access_token']}"}, timeout=10,
    )
    metricas.raise_for_status()
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(metricas.json(), indent=2) + "\n", encoding="utf-8")
    print(f"Métricas de caché guardadas en {salida}")


def consultar_codigos(corrida: str) -> set[str]:
    """Códigos en la base de los pedidos creados por esta corrida (cualquier estado)."""
    nombre = f"Carga {corrida}" if corrida else "Carga Prueba"
    consulta = f"SELECT DATABASE(); SELECT codigo FROM pedidos WHERE invitado_nombre = '{nombre}';"
    proceso = subprocess.run(
        [*COMPOSE, "exec", "-T", "mysql", "sh", "-c",
         f'MYSQL_PWD="$MYSQL_PASSWORD" exec mysql --user="$MYSQL_USER" --batch --skip-column-names {BASE_E2E}'],
        input=consulta, capture_output=True, text=True, encoding="utf-8", cwd=RAIZ, timeout=120,
    )
    if proceso.returncode != 0:
        raise VerificacionNoPermitida("La consulta a MySQL de carga falló (¿está levantado el contenedor?).")
    lineas = proceso.stdout.split()
    if not lineas or lineas[0] != BASE_E2E:
        raise VerificacionNoPermitida(f"La conexión no apunta a {BASE_E2E}.")
    return set(lineas[1:])


def estadisticas_pedidos(carpeta: Path) -> tuple[int, int] | None:
    archivo = carpeta / "locust_stats.csv"
    if not archivo.exists():
        return None
    with open(archivo, newline="", encoding="utf-8") as flujo:
        for fila in csv.DictReader(flujo):
            if fila["Name"] == "pedidos/crear":
                return int(fila["Request Count"]), int(fila["Failure Count"])
    return None


def cache_de_la_corrida(carpeta: Path) -> str:
    try:
        antes = json.loads((carpeta / "cache_antes.json").read_text(encoding="utf-8"))
        despues = json.loads((carpeta / "cache_despues.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "No medida (faltan cache_antes.json o cache_despues.json)."
    if antes.get("degradado") or despues.get("degradado"):
        return "No concluyente: alguna lectura se tomó con Redis degradado."
    aciertos = despues["aciertos"] - antes["aciertos"]
    fallos = despues["fallos"] - antes["fallos"]
    total = aciertos + fallos
    if aciertos < 0 or fallos < 0 or total == 0:
        return "No concluyente: los contadores no avanzaron o se reiniciaron durante la corrida."
    return f"{aciertos} aciertos, {fallos} fallos, tasa de acierto {100 * aciertos / total:.2f} % (ESC-01 pide ≥ 90 %)."


def resumen(carpeta: Path, corrida: str) -> None:
    confirmados: set[str] = set()
    for archivo in carpeta.glob("codigos_*.txt"):
        confirmados.update(archivo.read_text(encoding="utf-8").split())
    en_base = consultar_codigos(corrida)
    perdidos = sorted(confirmados - en_base)
    cifras = estadisticas_pedidos(carpeta)

    lineas = ["# Verificación de la corrida (entorno local)", "", f"- Corrida: `{corrida or 'sin etiqueta'}`"]
    if cifras:
        peticiones, fallos = cifras
        lineas.append(f"- Locust `pedidos/crear`: {peticiones} peticiones, {fallos} fallos, {peticiones - fallos} con 201.")
    else:
        lineas.append("- Locust: sin fila `pedidos/crear` en locust_stats.csv.")
    lineas += [
        f"- Códigos anotados con 201: {len(confirmados)}",
        f"- Filas en la base para esta corrida: {len(en_base)}",
        f"- Pedidos confirmados con 201 que NO están en la base: {len(perdidos)}",
        f"- Filas sin 201 anotado (respuesta no recibida a tiempo o en vuelo al cortar): {len(en_base - confirmados)}",
        f"- Caché de la carta: {cache_de_la_corrida(carpeta)}",
    ]
    if not confirmados:
        lineas.append("- «0 pedidos perdidos»: NO CONCLUYENTE (no hay códigos anotados; ¿faltó LOADTEST_SALIDA?).")
    else:
        lineas.append(f"- «0 pedidos perdidos»: {'CUMPLE' if not perdidos else 'NO CUMPLE'} en entorno local.")
    if perdidos:
        lineas.append(f"- Códigos perdidos (máx. 50): {', '.join(perdidos[:50])}")
    (carpeta / "verificacion.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("\n".join(lineas))


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="accion", required=True)
    cache = sub.add_parser("cache")
    cache.add_argument("--host", default="http://127.0.0.1:5000")
    cache.add_argument("--salida", required=True)
    final = sub.add_parser("resumen")
    final.add_argument("--carpeta", required=True)
    final.add_argument("--corrida", default="")
    opciones = parser.parse_args()
    try:
        if opciones.accion == "cache":
            guardar_cache(opciones.host.rstrip("/"), Path(opciones.salida))
        else:
            if not re.fullmatch(r"[A-Za-z0-9-]{0,40}", opciones.corrida):
                raise VerificacionNoPermitida("La etiqueta de corrida solo admite letras, números y guiones (máx. 40).")
            carpeta = Path(opciones.carpeta).resolve()
            if not carpeta.is_dir():
                raise VerificacionNoPermitida("La carpeta de la corrida no existe.")
            resumen(carpeta, opciones.corrida)
        return 0
    except (VerificacionNoPermitida, requests.RequestException) as error:
        print(f"RESGUARDO: {error}")
        return 3


if __name__ == "__main__":
    sys.exit(main())
