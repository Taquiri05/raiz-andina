"""Barrera contra bases no permitidas, válida en modo local y distribuido.

Solo se genera tráfico si `GET /api/health` informa `database == "raiz_andina_e2e"`. Hay dos defensas:

  1. `test_start`: cada proceso (local, maestro y cada worker) comprueba el destino apenas empieza la corrida.
  2. `exigir_base`: cada usuario virtual la llama en `on_start`, antes de su primera petición. Es la que garantiza
     que ningún proceso envíe tráfico sin haber verificado él mismo el host al que va a escribir.

Si un worker rechaza el destino, avisa al maestro para que detenga toda la corrida (código de salida 2).
"""
from __future__ import annotations

import logging

import gevent
import requests
from gevent.lock import Semaphore
from locust import events
from locust.exception import StopUser
from locust.runners import MasterRunner, WorkerRunner

registro = logging.getLogger("loadtests.barrera")
BASE_PERMITIDA = "raiz_andina_e2e"
MENSAJE_RECHAZO = "barrera_rechazada"

_resultados: dict[str, bool] = {}
_candado = Semaphore()


def base_informada(host: str) -> str | None:
    """Nombre de base que declara la API; None si no responde, no es 200 o no lo informa."""
    try:
        respuesta = requests.get(f"{host}/api/health", timeout=10, allow_redirects=False)
        if respuesta.status_code != 200:
            return None
        cuerpo = respuesta.json()
    except (requests.RequestException, ValueError):
        return None
    return cuerpo.get("database") if isinstance(cuerpo, dict) else None


def _destino_permitido(host: str) -> bool:
    with _candado:
        if host not in _resultados:
            _resultados[host] = bool(host) and base_informada(host) == BASE_PERMITIDA
        return _resultados[host]


def _detener(entorno, motivo: str) -> None:
    registro.error("ABORTADO: %s", motivo)
    entorno.process_exit_code = 2
    if entorno.runner is not None:
        # En otro greenlet: detener el runner desde el propio manejador interrumpiría este código a medias.
        gevent.spawn_later(0.1, entorno.runner.quit)


def rechazar(entorno, motivo: str) -> None:
    """Detiene la corrida completa. Desde un worker se pide al maestro que la detenga."""
    entorno.process_exit_code = 2
    if isinstance(entorno.runner, WorkerRunner):
        registro.error("ABORTADO: %s", motivo)
        entorno.runner.send_message(MENSAJE_RECHAZO, motivo)
    else:
        _detener(entorno, motivo)


def exigir_base(entorno, host: str | None) -> str:
    """Devuelve el host verificado o detiene al usuario virtual antes de que envíe nada."""
    destino = (host or "").rstrip("/")
    if not _destino_permitido(destino):
        rechazar(
            entorno,
            f"GET /api/health no informa database={BASE_PERMITIDA!r} (¿falta --host o la API no es la de carga?).",
        )
        raise StopUser()
    return destino


@events.init.add_listener
def _registrar_mensajes(environment, **_kwargs):
    if isinstance(environment.runner, MasterRunner):
        def al_rechazar(environment, msg, **_):
            _detener(environment, f"un worker rechazó el destino: {msg.data}")

        environment.runner.register_message(MENSAJE_RECHAZO, al_rechazar)


@events.test_start.add_listener
def _verificar_al_empezar(environment, **_kwargs):
    _resultados.clear()  # cada corrida vuelve a comprobar el destino
    host = (environment.host or "").rstrip("/")
    # Un worker puede no conocer el host todavía: en ese caso lo verifica cada usuario en `on_start`.
    if not host and isinstance(environment.runner, WorkerRunner):
        return
    if not _destino_permitido(host):
        rechazar(environment, f"GET /api/health no informa database={BASE_PERMITIDA!r} en el host indicado.")
