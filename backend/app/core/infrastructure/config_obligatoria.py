"""Variables de entorno obligatorias por entorno (limpieza previa a publicar el código).

La configuración ya no trae contraseñas ni claves por defecto: los valores salen de `backend/.env` o del entorno.
Si falta una variable que el entorno necesita, la aplicación NO arranca y el mensaje dice cuál es y dónde definirla.

  * development: DATABASE_URL_DEV
  * production:  DATABASE_URL, SECRET_KEY y JWT_SECRET_KEY
  * testing:     ninguna (SQLite en memoria y claves de prueba)

El mensaje nunca incluye valores, solo nombres de variables.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from ipaddress import ip_network

# entorno -> ((clave de app.config, variable de entorno), ...)
OBLIGATORIAS: dict[str, tuple[tuple[str, str], ...]] = {
    "development": (("SQLALCHEMY_DATABASE_URI", "DATABASE_URL_DEV"),),
    "production": (
        ("SQLALCHEMY_DATABASE_URI", "DATABASE_URL"),
        ("SECRET_KEY", "SECRET_KEY"),
        ("JWT_SECRET_KEY", "JWT_SECRET_KEY"),
    ),
    "testing": (),
}


# Un valor copiado tal cual de una plantilla (.env.example) trae marcadores como <CONTRASEÑA>: cuenta como no definido.
_MARCADOR = re.compile(r"<[^<>\s]+>")


class ConfiguracionIncompleta(RuntimeError):
    """Falta una variable de entorno obligatoria: la aplicación no arranca."""


def _problemas_de_correo(config: Mapping) -> list[str]:
    """Producción: el correo real (SMTP) necesita servidor y, si hay usuario, también su clave."""
    modo = str(config.get("MAIL_BACKEND") or "").lower()
    if modo in ("", "archivo"):
        return []
    if modo != "smtp":
        return [f"MAIL_BACKEND={modo!r} no sirve en producción: use smtp (o archivo solo para una demostración)."]
    problemas = []
    if not str(config.get("MAIL_SMTP_HOST") or "").strip():
        problemas.append("Con MAIL_BACKEND=smtp falta la variable MAIL_SMTP_HOST.")
    if str(config.get("MAIL_SMTP_USER") or "").strip() and not str(config.get("MAIL_SMTP_PASSWORD") or "").strip():
        problemas.append("MAIL_SMTP_USER está definida pero falta MAIL_SMTP_PASSWORD.")
    return problemas


def _redes_confiables_invalidas(config: Mapping) -> list[str]:
    """Entradas de TRUSTED_PROXY_CIDRS que no son una IP ni un CIDR válidos (en cualquier entorno)."""
    invalidas = []
    for entrada in config.get("TRUSTED_PROXY_CIDRS") or ():
        try:
            ip_network(str(entrada), strict=False)
        except ValueError:
            invalidas.append(str(entrada))
    return invalidas


def validar_configuracion(config: Mapping) -> None:
    """Comprueba que la configuración ya cargada trae las variables que su entorno exige."""
    entorno = config.get("ENTORNO")
    invalidas = _redes_confiables_invalidas(config)
    if invalidas:
        raise ConfiguracionIncompleta(
            "TRUSTED_PROXY_CIDRS tiene entradas que no son una IP ni un CIDR válido "
            f"({len(invalidas)}): corrígelas o quítalas. Un valor inválido haría que se ignore la IP real del cliente. "
            "La aplicación no arranca."
        )
    faltantes, con_marcador = [], []
    for clave, variable in OBLIGATORIAS.get(entorno, ()):
        valor = str(config.get(clave) or "").strip()
        if not valor:
            faltantes.append(variable)
        elif _MARCADOR.search(valor):
            con_marcador.append(variable)
    problemas_correo = _problemas_de_correo(config) if entorno == "production" else []
    if faltantes or con_marcador or problemas_correo:
        partes = []
        partes.extend(problemas_correo)
        if faltantes:
            partes.append(f"Falta la variable de entorno obligatoria para el entorno '{entorno}': {', '.join(faltantes)}.")
        if con_marcador:
            partes.append(
                f"La variable {', '.join(con_marcador)} conserva un marcador de la plantilla (texto entre signos menor y mayor): reemplázalo por el valor real."
            )
        partes.append(
            "Defínela en backend/.env o en el entorno del proceso (plantilla: backend/.env.example). La aplicación no arranca."
        )
        raise ConfiguracionIncompleta(" ".join(partes))
