"""Laboratorio local de k6. No se importa desde el backend de producción."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import time, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import ip_address, ip_network
import json
import os
from pathlib import Path
import re
import sys
import socket
from tempfile import gettempdir
from threading import Lock
from time import perf_counter, process_time, sleep
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tests.aislamiento import aislar_pytest

aislar_pytest()

PUERTOS_API = (6501, 6502)
PUERTO_GROQ = 6503
RED_LAB = ip_network("198.18.0.0/15")
REDIS_LAB = "redis://127.0.0.1:16579/15"
CLAVE_FICTICIA = "clave-groq-laboratorio"
RUTAS = {
    ("GET", "/__k6/ready"), ("GET", "/api/sedes"), ("GET", "/api/categorias"),
    ("GET", "/api/chatbot/estado"), ("POST", "/api/chatbot/conversacion"),
    ("GET", "/api/reservas/disponibilidad"), ("POST", "/api/reservas"), ("POST", "/api/takeaway"),
}
MODOS = {"normal", "lento", "timeout", "429", "500", "503", "malformado", "segunda_invalida"}


class Simulador(BaseHTTPRequestHandler):
    lock = Lock()
    modo = "normal"
    activas = 0
    pico = 0
    llamadas = 0

    def log_message(self, *_):
        pass

    def _json(self, estado, cuerpo):
        datos = json.dumps(cuerpo).encode()
        try:
            self.send_response(estado)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(datos)))
            self.end_headers()
            self.wfile.write(datos)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        if self.path != "/stats" or self.headers.get("X-K6-Lab") != self.server.marca:
            return self._json(404, {})
        with self.lock:
            datos = {"activas": self.activas, "pico": self.pico, "llamadas": self.llamadas, "modo": self.modo}
        self._json(200, datos)

    def do_POST(self):
        try:
            longitud = int(self.headers.get("Content-Length", "0"))
            if not 1 <= longitud <= 32_768:
                return self._json(413, {})
            datos = json.loads(self.rfile.read(longitud))
            if not isinstance(datos, dict):
                return self._json(400, {})
        except (TypeError, ValueError):
            return self._json(400, {})
        clase = type(self)
        if self.path == "/modo" and self.headers.get("X-K6-Lab") == self.server.marca:
            modo = datos.get("modo")
            if not isinstance(modo, str) or modo not in MODOS:
                return self._json(400, {})
            with self.lock:
                clase.modo = modo
            return self._json(200, {"modo": modo})
        if self.path != "/openai/v1/chat/completions" or self.headers.get("Authorization") != "Bearer " + CLAVE_FICTICIA:
            return self._json(404, {})
        with self.lock:
            modo = clase.modo
            clase.activas += 1
            clase.llamadas += 1
            clase.pico = max(clase.pico, clase.activas)
        try:
            if modo in {"429", "500", "503"}:
                return self._json(int(modo), {"error": {"code": "service_unavailable"}})
            if modo == "malformado":
                return self._json(200, {"choices": []})
            sleep({"lento": .8, "timeout": 8}.get(modo, .08))
            segundo = datos["messages"][-1]["role"] == "tool"
            if segundo and modo != "segunda_invalida":
                opcion = {"finish_reason": "stop", "message": {"content": "Con gusto. [[hechos]]"}}
            else:
                argumentos = "{" if segundo else "{}"
                opcion = {"finish_reason": "tool_calls", "message": {"tool_calls": [{
                    "id": "sim-2" if segundo else "sim-1", "type": "function",
                    "function": {"name": "consultar_sedes", "arguments": argumentos},
                }]}}
            self._json(200, {"choices": [opcion]})
        finally:
            with self.lock:
                clase.activas -= 1


class ServidorOchoHilos(WSGIServer):
    multithread = True
    request_queue_size = 128

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.hilos = ThreadPoolExecutor(max_workers=8)

    def process_request(self, request, client_address):
        self.hilos.submit(super().process_request, request, client_address)

    def server_close(self):
        super().server_close()
        self.hilos.shutdown(wait=True)


class AccesoSilencioso(WSGIRequestHandler):
    def log_request(self, *args, **kwargs):
        pass


def crear_laboratorio(marca, base, inicializar, puerto):
    import redis
    from flask import abort, jsonify, request
    from sqlalchemy import URL, event
    from config import TestingConfig
    from app import create_app
    from app.extensions import db
    from app.core.domain.tiempo import hoy_lima
    from app.models import Producto
    from app.models.mesa import Mesa
    from app.models.categoria import Categoria
    from app.models.sede import Sede
    from app.modules.chatbot.infrastructure import groq

    if inicializar == base.exists():
        raise SystemExit("Inicialice una base temporal nueva antes de levantar las réplicas.")
    cliente_redis = redis.Redis.from_url(REDIS_LAB, socket_timeout=.5, socket_connect_timeout=.5)
    if inicializar:
        if cliente_redis.dbsize() != 0 or not cliente_redis.set("k6:marca", marca, nx=True):
            raise SystemExit("Redis de prueba no está vacío.")
    elif cliente_redis.get("k6:marca") != marca.encode():
        raise SystemExit("Redis de laboratorio sin la marca esperada.")
    TestingConfig.SQLALCHEMY_DATABASE_URI = URL.create("sqlite", database=base.as_posix())
    TestingConfig.SENTRY_DSN = None
    TestingConfig.PAGO_GATEWAY_CLASS = "tests.pasarela_e2e.PasarelaE2E"
    try:
        socket.getaddrinfo("raiz-k6-egress.invalid", 443)
    except AssertionError:
        pass
    else:
        raise SystemExit("La guarda de red externa no está instalada.")
    app = create_app("testing")
    app.extensions["redis"] = cliente_redis
    app.config.update(CHATBOT_ENABLED=True, GROQ_API_KEY=CLAVE_FICTICIA, CHATBOT_TIMEOUT_S=2,
                      TRUSTED_PROXY_CIDRS=("127.0.0.1/32",))
    groq.URL = f"http://127.0.0.1:{PUERTO_GROQ}/openai/v1/chat/completions"
    if inicializar:
        with app.app_context():
            db.create_all()
            db.session.add(Sede(id=1, nombre="Sede laboratorio", direccion="Datos sintéticos",
                                hora_apertura=time(8), hora_cierre=time(23), activa=True))
            db.session.flush()
            db.session.add(Categoria(id=1, sede_id=1, nombre="Carta laboratorio"))
            db.session.flush()
            db.session.add(Producto(id=1, sede_id=1, categoria_id=1, nombre="Plato laboratorio",
                                    descripcion="Producto sintético", precio=15, activo=True))
            db.session.add_all([Mesa(sede_id=1, numero=n, capacidad=4, tipo_ocasion="familiar")
                                for n in range(1, 13)])
            db.session.commit()
        print("SQLite y Redis de laboratorio inicializados.")
        return

    sql_lock = Lock()
    sql = {"cantidad": 0, "ms": 0.0}
    with app.app_context():
        engine = db.engine

    @event.listens_for(engine, "before_cursor_execute")
    def antes_sql(conn, cursor, statement, parameters, context, executemany):
        context.raiz_k6_inicio = perf_counter()

    @event.listens_for(engine, "after_cursor_execute")
    def despues_sql(conn, cursor, statement, parameters, context, executemany):
        demora = 1000 * (perf_counter() - context.raiz_k6_inicio)
        with sql_lock:
            sql["cantidad"] += 1
            sql["ms"] += demora

    def restringir(environ, start_response):
        # Las cabeceras de simulación se interpretan solo en este servidor loopback y con marca del laboratorio.
        environ.pop("HTTP_CF_CONNECTING_IP", None)
        if environ.get("REMOTE_ADDR") == "127.0.0.1" and environ.get("HTTP_X_K6_LAB") == marca:
            try:
                ip = ip_address(environ.get("HTTP_X_K6_IP", ""))
            except ValueError:
                ip = None
            if ip is not None and ip in RED_LAB:
                environ["HTTP_CF_CONNECTING_IP"] = str(ip)
        return app.wsgi_app_original(environ, start_response)

    app.wsgi_app_original = app.wsgi_app
    app.wsgi_app = restringir

    @app.before_request
    def restringir_rutas():
        if request.headers.get("X-K6-Lab") != marca:
            abort(404)
        pago_sintetico = request.method == "POST" and re.fullmatch(r"/api/pedidos/[1-9][0-9]*/pagos", request.path)
        if (request.method, request.path) not in RUTAS and not pago_sintetico:
            abort(404)

    @app.get("/__k6/ready")
    def listo():
        slots = cliente_redis.mget([f"chatbot:cupo:{i}" for i in range(4)])
        info = cliente_redis.info()
        with sql_lock:
            sql_actual = sql.copy()
        return jsonify(marca=marca, entorno="k6-aislado", replica=puerto, sqlite=sql_actual,
                       redis={"ops_s": info["instantaneous_ops_per_sec"], "memoria": info["used_memory"],
                              "rechazos": info["rejected_connections"]},
                       ocupados=sum(v is not None for v in slots), cpu_s=process_time(),
                       fecha=(hoy_lima() + timedelta(days=3)).isoformat())

    with make_server("127.0.0.1", puerto, app, ServidorOchoHilos, AccesoSilencioso) as servidor:
        print(f"Réplica aislada en {puerto}.", flush=True)
        servidor.serve_forever()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("modo", choices=("init", "groq", "api"))
    parser.add_argument("--puerto", type=int, choices=PUERTOS_API, default=PUERTOS_API[0])
    args = parser.parse_args()
    marca = os.environ.get("RAIZ_K6_MARCA", "")
    if not re.fullmatch(r"[0-9a-f]{32}", marca):
        parser.error("RAIZ_K6_MARCA debe ser un UUID hexadecimal de 32 caracteres.")
    if args.modo == "groq":
        with ThreadingHTTPServer(("127.0.0.1", PUERTO_GROQ), Simulador) as servidor:
            servidor.marca = marca
            servidor.serve_forever()
    else:
        base = Path(gettempdir()) / f"raiz-k6-{marca}.sqlite"
        crear_laboratorio(marca, base, args.modo == "init", args.puerto)


if __name__ == "__main__":
    main()
