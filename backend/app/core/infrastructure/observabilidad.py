"""Observabilidad opcional: Sentry solo si hay SENTRY_DSN y el paquete está instalado."""
import logging
import os
from collections.abc import Mapping

logger = logging.getLogger(__name__)


def inicializar_sentry(config: Mapping) -> bool:
    """Activa Sentry y devuelve True; sin DSN no hace nada (no importa el paquete ni abre conexiones).

    `sentry-sdk` NO está en requirements.txt (dependencia pendiente de aprobación): si hay DSN pero falta el
    paquete se avisa una vez en el log y la aplicación sigue arrancando. No envía datos personales
    (`send_default_pii=False`: sin cookies, cabeceras de autorización ni IP de usuarios).
    """
    dsn = str(config.get("SENTRY_DSN") or "").strip()
    if not dsn:
        return False
    try:
        import sentry_sdk
    except ImportError:
        logger.warning("SENTRY_DSN está definido pero sentry-sdk no está instalado: Sentry queda desactivado.")
        return False
    sentry_sdk.init(
        dsn=dsn,
        environment=config.get("ENTORNO"),
        release=os.getenv("SENTRY_RELEASE") or None,
        traces_sample_rate=float(config.get("SENTRY_TRACES_SAMPLE_RATE") or 0),
        send_default_pii=False,
    )
    return True
