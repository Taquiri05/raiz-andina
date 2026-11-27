"""Mide el PATCH de Cocina hasta la entrega de pedido_actualizado por Socket.IO."""

import argparse
import getpass
import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from statistics import median
from threading import Event, Lock
from time import perf_counter
from urllib.parse import urlsplit

import requests
import socketio


def sesion_http():
    sesion = requests.Session()
    sesion.trust_env = False
    return sesion


def login(http, api, email, password):
    respuesta = http.post(
        f"{api}/auth/login",
        json={"email": email, "password": password},
        allow_redirects=False,
        timeout=8,
    )
    if respuesta.status_code != 200:
        raise RuntimeError(f"El inicio de sesión devolvió HTTP {respuesta.status_code}.")
    return respuesta.json()["access_token"]


def percentil(muestras, porcentaje):
    return sorted(muestras)[math.ceil(len(muestras) * porcentaje / 100) - 1]


class Medicion:
    def __init__(self, clientes):
        self.clientes = clientes
        self.entregas = {}
        self.completa = Event()
        self.candado = Lock()
        self.pedido = None
        self.inicio = None

    def recibir(self, indice, datos):
        llegada = perf_counter()
        with self.candado:
            if self.inicio is None or datos.get("pedido_id") != self.pedido or datos.get("estado") != "EN_PREPARACION":
                return
            self.entregas.setdefault(indice, (llegada - self.inicio) * 1000)
            if len(self.entregas) == self.clientes:
                self.completa.set()

    def medir(self, pedido, cambiar, espera):
        with self.candado:
            self.pedido = pedido
            self.entregas.clear()
            self.completa.clear()
            self.inicio = perf_counter()
        try:
            cambiar()
            self.completa.wait(espera)
        finally:
            with self.candado:
                self.inicio = None
        return list(self.entregas.values())


def ejecutar(args):
    origen = urlsplit(args.url)
    if (
        origen.scheme != "http" or origen.hostname != "127.0.0.1"
        or origen.port is None or origen.username is not None or origen.path not in ("", "/")
        or origen.query or origen.fragment
    ):
        raise RuntimeError("Usa una URL local explícita con http://127.0.0.1 y su puerto.")
    url = args.url.rstrip("/")
    api = f"{url}/api"
    sockets = []
    with sesion_http() as http, ThreadPoolExecutor(max_workers=min(20, args.clientes)) as grupo:
        health = http.get(f"{api}/health", timeout=5, allow_redirects=False)
        if health.status_code != 200 or health.json().get("database") != "raiz_andina_e2e":
            raise RuntimeError("GET /api/health no confirmó la base raiz_andina_e2e. No se autentica ni se escribe.")

        if args.credenciales_stdin:
            claves = json.load(sys.stdin)
        else:
            claves = {
                "cocina": getpass.getpass("Contraseña del usuario de Cocina: "),
                "cliente": getpass.getpass("Contraseña del usuario cliente: "),
            }
        cocina = login(http, api, args.cocina_email, claves["cocina"])
        cliente = login(http, api, args.cliente_email, claves["cliente"])
        headers = {"Authorization": f"Bearer {cocina}"}
        medicion = Medicion(args.clientes)
        transportes = set()

        def conectar(indice, socket):
            socket.on("pedido_actualizado", lambda datos: medicion.recibir(indice, datos))
            socket.connect(url, auth={"token": cliente}, transports=[args.transporte], wait_timeout=10)

        def suscribir(socket, evento, pedido):
            respuesta = socket.call(evento, {"pedido_id": pedido}, timeout=10)
            if not isinstance(respuesta, dict) or respuesta.get("ok") is not True:
                raise RuntimeError("Socket.IO no confirmó la suscripción al pedido del cliente.")

        def cambiar(pedido):
            respuesta = http.patch(
                f"{api}/pedidos/{pedido}/estado", json={"estado": "EN_PREPARACION"},
                headers=headers, allow_redirects=False, timeout=args.espera,
            )
            if respuesta.status_code != 200:
                raise RuntimeError(f"El cambio de estado devolvió HTTP {respuesta.status_code}.")

        def cerrar(socket):
            if socket.connected:
                socket.disconnect()

        with ExitStack() as recursos:
            try:
                for _ in range(args.clientes):
                    sesion = recursos.enter_context(sesion_http())
                    sockets.append(socketio.Client(reconnection=False, http_session=sesion, request_timeout=12))
                list(grupo.map(conectar, range(args.clientes), sockets))
                transportes.update(socket.transport() for socket in sockets)
                print(f"Conexiones: {len(sockets)}; transporte: {', '.join(sorted(transportes))}", flush=True)

                muestras = []
                for indice, pedido in enumerate(args.pedido_id, 1):
                    list(grupo.map(lambda socket: suscribir(socket, "seguir_pedido", pedido), sockets))
                    if not all(socket.connected for socket in sockets):
                        raise RuntimeError("No estaban conectados todos los clientes al iniciar el PATCH.")
                    entregas = medicion.medir(pedido, lambda: cambiar(pedido), args.espera)
                    muestras.extend(entregas)
                    print(f"Ronda {indice}: {len(entregas)}/{args.clientes} eventos recibidos.", flush=True)
                    list(grupo.map(lambda socket: suscribir(socket, "dejar_pedido", pedido), sockets))
            finally:
                list(grupo.map(cerrar, sockets))

    esperadas = args.clientes * len(args.pedido_id)
    print(f"Entregas: {len(muestras)}/{esperadas}. Meta de p95: 2000 ms.")
    if not muestras:
        return 1
    p95 = percentil(muestras, 95)
    print(f"p50={median(muestras):.2f} ms; p95={p95:.2f} ms; p99={percentil(muestras, 99):.2f} ms")
    return int(len(muestras) != esperadas or p95 > 2000)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--cocina-email", required=True)
    parser.add_argument("--cliente-email", required=True)
    parser.add_argument("--pedido-id", type=int, nargs="+", required=True,
                        help="Pedidos del cliente en RECIBIDO con pago confirmado, uno por ronda.")
    parser.add_argument("--clientes", type=int, default=100)
    parser.add_argument("--espera", type=float, default=8)
    parser.add_argument("--transporte", choices=("websocket", "polling"), default="websocket")
    parser.add_argument("--credenciales-stdin", action="store_true",
                        help="Lee de stdin un objeto JSON con las contraseñas cocina y cliente.")
    args = parser.parse_args()
    if not 1 <= args.clientes <= 200 or not 2 < args.espera <= 30:
        parser.error("Usa entre 1 y 200 clientes y una espera mayor a 2 y menor o igual a 30 s.")
    if min(args.pedido_id) < 1 or len(set(args.pedido_id)) != len(args.pedido_id):
        parser.error("Los pedidos deben ser positivos y distintos.")
    try:
        return ejecutar(args)
    except RuntimeError as error:
        print(error, file=sys.stderr)
    except (requests.RequestException, socketio.exceptions.SocketIOError, KeyError, ValueError) as error:
        print(f"Medición incompleta ({type(error).__name__}).", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
