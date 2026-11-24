"""Base de datos alterna para verificación y E2E, con resguardo (higiene de datos de prueba).

`DB_NAME_OVERRIDE` reemplaza SOLO el nombre de la base de la conexión normal: usuario, contraseña y host siguen
saliendo de la configuración existente (`DATABASE_URL_DEV`). Nunca se imprime la URI.

Resguardo (lista cerrada):
  * solo se aceptan `raiz_andina_verif` y `raiz_andina_e2e`;
  * solo con la configuración `development` (ni `testing` ni `production`);
  * cualquier otro valor —incluido el nombre de la base de desarrollo— hace que la app se NIEGUE a arrancar.
Sin la variable, el comportamiento es exactamente el de siempre.
"""
from __future__ import annotations

import logging
import os
from collections.abc import MutableMapping
from typing import Mapping

from sqlalchemy.engine import make_url

VARIABLE = "DB_NAME_OVERRIDE"
BASES_PERMITIDAS = ("raiz_andina_verif", "raiz_andina_e2e")
ENTORNO_PERMITIDO = "development"

logger = logging.getLogger(__name__)


class BaseAlternaNoPermitida(RuntimeError):
    """El valor de DB_NAME_OVERRIDE o el entorno no pasan el resguardo: la app no arranca."""


def _corto(valor: str) -> str:
    return valor if len(valor) <= 40 else valor[:40] + "…"


def aplicar_base_alterna(config: MutableMapping, env: Mapping[str, str] | None = None) -> str | None:
    """Aplica DB_NAME_OVERRIDE a `config["SQLALCHEMY_DATABASE_URI"]`; devuelve el nombre aplicado o None."""
    entorno_proceso = os.environ if env is None else env
    solicitado = (entorno_proceso.get(VARIABLE) or "").strip()
    if not solicitado:
        return None

    if config.get("ENTORNO") != ENTORNO_PERMITIDO:
        raise BaseAlternaNoPermitida(
            f"{VARIABLE} solo se acepta con la configuración '{ENTORNO_PERMITIDO}' "
            f"(entorno actual: '{config.get('ENTORNO')}'). La aplicación no arranca."
        )
    if solicitado not in BASES_PERMITIDAS:
        raise BaseAlternaNoPermitida(
            f"{VARIABLE}='{_corto(solicitado)}' no está permitido. Valores aceptados: {', '.join(BASES_PERMITIDAS)}. "
            "La aplicación no arranca."
        )

    uri = config.get("SQLALCHEMY_DATABASE_URI")
    if not uri:
        raise BaseAlternaNoPermitida(f"{VARIABLE} no puede aplicarse: no hay conexión configurada.")
    try:
        url = make_url(str(uri))
    except Exception:  # noqa: BLE001 - no se propaga el texto de la URI (puede traer la contraseña)
        raise BaseAlternaNoPermitida(f"{VARIABLE} no puede aplicarse: la conexión configurada no es válida.") from None
    if not url.get_backend_name().startswith("mysql"):
        raise BaseAlternaNoPermitida(f"{VARIABLE} solo se aplica a conexiones MySQL.")

    config["SQLALCHEMY_DATABASE_URI"] = url.set(database=solicitado).render_as_string(hide_password=False)
    config["BASE_ALTERNA_ACTIVA"] = solicitado  # solo existe si el override pasó el resguardo (development)
    logger.warning("Base alterna activa: %s (DB_NAME_OVERRIDE).", solicitado)
    return solicitado
