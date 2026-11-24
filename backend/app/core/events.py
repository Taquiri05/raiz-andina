"""Bus síncrono de eventos de dominio.

Los servicios publican eventos solo después de confirmar su transacción. El
bus no conoce modelos ni módulos de negocio: los suscriptores reciben un
diccionario serializable y cualquier fallo suyo se aísla de la operación que
originó el evento.
"""
import logging
from collections import defaultdict
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

_suscriptores: dict[str, list[Callable[[dict[str, Any]], None]]] = defaultdict(list)


def subscribe(evento: str, handler: Callable[[dict[str, Any]], None]) -> Callable[[], None]:
    """Suscribe un handler y devuelve una función para retirarlo.

    Registrar dos veces la misma función no duplica la reacción. Eso permite
    que la application factory cree varias aplicaciones de prueba sin repetir
    emisiones de los suscriptores de infraestructura.
    """
    if handler not in _suscriptores[evento]:
        _suscriptores[evento].append(handler)

    def unsubscribe() -> None:
        handlers = _suscriptores.get(evento, [])
        if handler in handlers:
            handlers.remove(handler)

    return unsubscribe


def publish(evento: str, datos: dict[str, Any]) -> None:
    """Despacha un evento a todos sus suscriptores sin afectar al publicador."""
    for handler in tuple(_suscriptores.get(evento, ())):
        try:
            handler(dict(datos))
        except Exception:
            logger.exception(
                "Falló el suscriptor %s al procesar el evento de dominio %s.",
                getattr(handler, "__name__", handler.__class__.__name__),
                evento,
            )
