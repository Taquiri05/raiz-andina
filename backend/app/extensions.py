"""Instancias globales de extensiones Flask (patrón Application Factory)."""
import logging
import time
from ipaddress import ip_address, ip_network

import redis as redis_lib
from flask import Flask, current_app, request
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_marshmallow import Marshmallow
from flask_migrate import Migrate
from flask_socketio import SocketIO
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
jwt = JWTManager()
ma = Marshmallow()
migrate = Migrate()
def redes_confiables(valores) -> list:
    """Convierte TRUSTED_PROXY_CIDRS (CIDR o IP exacta) en redes; ignora las entradas inválidas."""
    redes = []
    for red in valores or ():
        try:
            redes.append(ip_network(red, strict=False))
        except ValueError:
            continue
    return redes


def ip_cliente_limitador() -> str:
    """Retorna CF-Connecting-IP solo cuando el proxy remoto es confiable.

    `CF-Connecting-IP` no es una prueba de identidad por sí mismo: cualquier
    cliente puede forjarlo si alcanza el origen directamente. La variable
    `TRUSTED_PROXY_CIDRS` contiene las redes/IP de Cloudflare o del proxy que
    termina TLS y se evalúa contra `request.remote_addr` antes de confiar en
    la cabecera.
    """
    remote_addr = request.remote_addr or "desconocida"
    try:
        remoto = ip_address(remote_addr)
    except ValueError:
        return remote_addr

    redes = redes_confiables(current_app.config.get("TRUSTED_PROXY_CIDRS", ()))
    if not any(remoto in red for red in redes):
        return remote_addr

    cf_connecting_ip = request.headers.get("CF-Connecting-IP", "").strip()
    try:
        return str(ip_address(cf_connecting_ip))
    except ValueError:
        return remote_addr


def ip_real_del_cliente() -> str:
    """IP del cliente para el limitador y la auditoría: la de CF-Connecting-IP solo si el proxy es de confianza."""
    return ip_cliente_limitador()


limiter = Limiter(key_func=ip_real_del_cliente)
# `threading` + simple-websocket es compatible con Gunicorn gthread. Un
# proceso Socket.IO no se distribuye entre workers de Gunicorn: las réplicas
# horizontales se coordinan con `message_queue` Redis (init_socketio).
socketio = SocketIO(async_mode="threading")

# Prefijo de clave para la lista de revocación de JWT (database.md §5).
_PREFIJO_BLOCKLIST = "jwt:revocado:"
_PREFIJO_SESIONES = "jwt:sesiones_desde:"   # marca por cuenta: todo token emitido hasta ese segundo queda revocado
logger = logging.getLogger(__name__)


def registrar_redis_no_disponible(operacion: str, error: Exception) -> None:
    """Registra una sola vez cada caída de Redis por instancia Flask.

    Redis no es fuente de verdad. Cada operación que puede degradarse llama a
    este helper al capturar un RedisError; las peticiones posteriores no llenan
    los logs hasta que alguna operación confirme su recuperación.
    """
    estado = current_app.extensions.setdefault("redis_degradado", {"activo": False})
    if not estado["activo"]:
        logger.warning(
            "Redis no disponible durante %s; se activa el modo degradado (%s).",
            operacion,
            error.__class__.__name__,
        )
        estado["activo"] = True


def registrar_redis_recuperado() -> None:
    """Cierra el estado degradado y deja una única traza de recuperación."""
    estado = current_app.extensions.setdefault("redis_degradado", {"activo": False})
    if estado["activo"]:
        logger.info("Redis volvió a estar disponible; se desactiva el modo degradado.")
        estado["activo"] = False


def init_redis(app: Flask) -> None:
    """
    Crea el cliente Redis para esta instancia de la app y lo guarda en
    `app.extensions["redis"]`.

    En pruebas y en el modo local explícito `USE_FAKE_REDIS=1` usa fakeredis
    (servidor en memoria, aislado por instancia de app). En producción exige
    `REDIS_URL`. Si el servicio deja de responder durante la operación, las
    funcionalidades no críticas degradan de forma explícita: caché a MySQL,
    blocklist JWT fail-open y rate limit local por proceso.
    """
    if app.config.get("TESTING") or app.config.get("USE_FAKE_REDIS"):
        import fakeredis

        cliente = fakeredis.FakeRedis(decode_responses=True)
    else:
        redis_url = app.config.get("REDIS_URL")
        if not redis_url:
            raise RuntimeError(
                "REDIS_URL no está configurado. Define la variable de entorno "
                "REDIS_URL (ej. redis://localhost:6379/0) — Redis es requerido "
                "para la revocación de JWT y el rate limiting (database.md §5)."
            )
        cliente = redis_lib.from_url(redis_url, decode_responses=True)

    app.extensions["redis"] = cliente


def get_redis():
    """Retorna el cliente Redis de la app actual."""
    return current_app.extensions["redis"]


def init_socketio(app: Flask) -> None:
    """
    Inicializa Socket.IO con los mismos orígenes que CORS (RF-PED-05).

    Si `SOCKETIO_MESSAGE_QUEUE` está configurada, Redis propaga eventos y
    rooms entre réplicas. Sin esa variable (pytest y entorno local mínimo),
    Socket.IO usa su manager en proceso para no exigir Redis.

    `init_app` reemplaza `socketio.server` por una instancia nueva en cada
    llamada, así que los event handlers se re-registran aquí mismo cada vez
    (ver `app.sockets.registrar_eventos`) en vez de depender de decoradores
    a nivel de módulo, que solo se ejecutarían una vez por proceso.
    """
    origins = [o.strip() for o in app.config.get("CORS_ORIGINS", "").split(",") if o.strip()]
    # Flask-SocketIO conserva ``server_options`` al volver a ejecutar
    # ``init_app`` sobre esta extensión global. Sin limpiarlas, una app de
    # producción creada antes deja su RedisManager en la siguiente app de
    # pruebas aunque esta no tenga cola configurada.
    opciones_servidor = getattr(socketio, "server_options", None)
    if opciones_servidor is not None:
        for opcion in ("message_queue", "channel", "client_manager"):
            opciones_servidor.pop(opcion, None)
    opciones = {}
    if app.config.get("SOCKETIO_MESSAGE_QUEUE"):
        opciones = {
            "message_queue": app.config["SOCKETIO_MESSAGE_QUEUE"],
            "channel": app.config["SOCKETIO_REDIS_CHANNEL"],
        }
    socketio.init_app(app, cors_allowed_origins=origins or "*", **opciones)

    from app.sockets import registrar_eventos

    registrar_eventos(socketio)


def agregar_token_blocklist(jti: str, segundos_restantes: int) -> None:
    """
    Agrega un JTI a la lista de revocación en Redis (clave `jwt:revocado:{jti}`),
    con TTL igual al tiempo de vida restante del token (RF-AUT-04).
    """
    ttl = max(int(segundos_restantes), 1)
    try:
        get_redis().set(f"{_PREFIJO_BLOCKLIST}{jti}", "1", ex=ttl)
    except redis_lib.exceptions.RedisError as error:
        # Política explícita ESC-07/12: el logout no devuelve 500 si Redis
        # cayó, pero su revocación no podrá propagarse hasta que vuelva.
        registrar_redis_no_disponible("registrar token revocado", error)
    else:
        registrar_redis_recuperado()


def revocar_sesiones_usuario(usuario_id: int) -> None:
    """Cierra todas las sesiones de una cuenta: los tokens emitidos hasta este segundo dejan de valer.

    Guarda la marca de tiempo en `jwt:sesiones_desde:{id}` con el TTL del refresh token (el último que podría seguir
    vigente). Un inicio de sesión posterior emite tokens más nuevos que la marca y funciona con normalidad.
    """
    ttl = int(current_app.config["JWT_REFRESH_TOKEN_EXPIRES"].total_seconds())
    try:
        get_redis().set(f"{_PREFIJO_SESIONES}{int(usuario_id)}", str(int(time.time())), ex=max(ttl, 1))
    except redis_lib.exceptions.RedisError as error:
        registrar_redis_no_disponible("cerrar las sesiones de una cuenta", error)
    else:
        registrar_redis_recuperado()


def es_token_blocklist(jti: str, usuario_id: int | str | None = None, emitido_en: int | None = None) -> bool:
    """Verifica un JTI (y, si se informan, la marca de cierre de sesiones de la cuenta); ante caída de Redis, fail-open."""
    try:
        bloqueado = get_redis().exists(f"{_PREFIJO_BLOCKLIST}{jti}") > 0
        if not bloqueado and usuario_id is not None and emitido_en is not None:
            desde = get_redis().get(f"{_PREFIJO_SESIONES}{int(usuario_id)}")
            bloqueado = desde is not None and int(emitido_en) <= int(desde)
    except redis_lib.exceptions.RedisError as error:
        # Decisión explícita: la exposición se limita al TTL de access JWT
        # (15 min), evitando que una caída de Redis derribe rutas protegidas.
        registrar_redis_no_disponible("consultar token revocado", error)
        return False
    registrar_redis_recuperado()
    return bloqueado
