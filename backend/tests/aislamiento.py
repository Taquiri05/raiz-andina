"""Aislamiento de las pruebas de backend, incluidos los arranques en otro proceso."""
import os
import sys
from ipaddress import ip_address

import dotenv


def _es_loopback(host):
    if host in ("localhost", b"localhost"):
        return True
    try:
        return ip_address(host.decode("ascii") if isinstance(host, bytes) else host).is_loopback
    except (ValueError, TypeError):
        return False


def _bloquear_red_externa(evento, argumentos):
    if evento in ("socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr"):
        host = argumentos[0]
    elif evento in ("socket.connect", "socket.sendto", "socket.getnameinfo"):
        direccion = argumentos[0] if evento == "socket.getnameinfo" else argumentos[1]
        host = direccion[0] if isinstance(direccion, tuple) else None
    else:
        return
    if host is not None and not _es_loopback(host):
        raise AssertionError("Red externa bloqueada durante pytest: simule el proveedor.")


def bloquear_red_externa():
    sys.addaudithook(_bloquear_red_externa)


def _omitir_dotenv(*args, **kwargs):
    return False


def aislar_pytest():
    os.environ["PYTHON_DOTENV_DISABLED"] = "1"
    for variable in ("MP_ACCESS_TOKEN", "MP_PUBLIC_KEY", "MP_WEBHOOK_SECRET"):
        os.environ.pop(variable, None)
    # python-dotenv anterior a 1.2.0 no reconoce PYTHON_DOTENV_DISABLED.
    dotenv.load_dotenv = _omitir_dotenv
    bloquear_red_externa()
