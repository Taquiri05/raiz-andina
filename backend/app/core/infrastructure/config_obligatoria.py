"""Variables de entorno obligatorias por entorno (limpieza previa a publicar el código).

La configuración ya no trae contraseñas ni claves por defecto: los valores salen de `backend/.env` o del entorno.
Si falta una variable que el entorno necesita, la aplicación NO arranca y el mensaje dice cuál es y dónde definirla.

  * development: DATABASE_URL_DEV
  * production:  MySQL, Redis, claves de firma y orígenes HTTPS explícitos
  * testing:     ninguna (SQLite en memoria y claves de prueba)

El mensaje nunca incluye valores, solo nombres de variables.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from ipaddress import ip_address, ip_network
from urllib.parse import parse_qsl, urlencode, urlsplit

from limits import parse_many
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

# entorno -> ((clave de app.config, variable de entorno), ...)
OBLIGATORIAS: dict[str, tuple[tuple[str, str], ...]] = {
    "development": (("SQLALCHEMY_DATABASE_URI", "DATABASE_URL_DEV"),),
    "production": (
        ("SQLALCHEMY_DATABASE_URI", "DATABASE_URL"),
        ("SECRET_KEY", "SECRET_KEY"),
        ("JWT_SECRET_KEY", "JWT_SECRET_KEY"),
        ("REDIS_URL", "REDIS_URL"),
        ("CORS_ORIGINS", "CORS_ORIGINS"),
        ("FRONTEND_URL", "FRONTEND_URL"),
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
        return ["MAIL_BACKEND no sirve en producción: use smtp (o archivo solo para una demostración)."]
    problemas = []
    if config.get("MAIL_SMTP_TLS") is not True:
        problemas.append("MAIL_SMTP_TLS debe estar activado en producción con MAIL_BACKEND=smtp.")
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


def _host_no_local(host: str | None) -> bool:
    if not host:
        return False
    nombre = host.lower().rstrip(".")
    if nombre in {"localhost", "localhost.localdomain"} or nombre.endswith(".localhost"):
        return False
    try:
        direccion = ip_address(nombre)
    except ValueError:
        return bool(re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", nombre)) and not nombre.replace(".", "").isdigit()
    direccion = getattr(direccion, "ipv4_mapped", None) or direccion
    return not (direccion.is_loopback or direccion.is_unspecified)


def _mysql_explicito(valor: str) -> bool:
    try:
        destino = make_url(valor)
    except (ArgumentError, ValueError):
        return False
    return (
        destino.drivername == "mysql+pymysql"
        and bool(destino.database)
        and _host_no_local(destino.host)
        and not {"host", "unix_socket", "read_default_file", "read_default_group"}.intersection(destino.query)
        and not any(opcion.lower().startswith(("ssl", "tls")) for opcion in destino.query)
    )


def url_redis_produccion(valor: str | None, variable: str = "REDIS_URL") -> str:
    """Normaliza la URL que reciben tanto redis-py como Flask-Limiter y Socket.IO."""
    opciones_seguras = {"ssl_cert_reqs": "required", "ssl_check_hostname": "true"}
    mensaje = f"{variable} debe usar rediss:// con host no local y verificación de CA y hostname."
    try:
        destino = urlsplit((valor or "").strip())
        puerto = destino.port
    except ValueError:
        raise ConfiguracionIncompleta(mensaje) from None
    if (
        destino.scheme != "rediss"
        or not _host_no_local(destino.hostname)
        or puerto == 0
        or destino.fragment
        or (destino.path not in ("", "/") and not re.fullmatch(r"/[0-9]+", destino.path))
    ):
        raise ConfiguracionIncompleta(mensaje)
    for clave, opcion in parse_qsl(destino.query, keep_blank_values=True):
        if opciones_seguras.get(clave) != opcion.lower():
            raise ConfiguracionIncompleta(mensaje)
    return destino._replace(query=urlencode(opciones_seguras)).geturl()


def _origen_https(valor: str, permitir_barra: bool = False) -> bool:
    if any(caracter.isspace() or caracter in "\\?#" for caracter in valor):
        return False
    try:
        destino = urlsplit(valor)
        _ = destino.port
        return (
            destino.scheme == "https"
            and _host_no_local(destino.hostname)
            and destino.username is None
            and (destino.path == "" or permitir_barra and destino.path == "/")
        )
    except ValueError:
        return False


_MARCAS_CLAVE = (
    "definir_en_entorno", "change-me", "changeme", "replace-with", "not-for-production",
    "testing-only", "example", "ejemplo", "solo-para-pruebas", "supersecret", "your-secret",
)
_LIMITES = ("RATELIMIT_LOGIN", "RATELIMIT_RECUPERAR", "RATELIMIT_RESERVA_ACCESO", "RATELIMIT_LISTA_ESPERA")


def _problemas_claves(config: Mapping, sin_valor: set[str]) -> list[str]:
    nombres = ("SECRET_KEY", "JWT_SECRET_KEY")
    claves = {nombre: config[nombre] for nombre in nombres if nombre not in sin_valor}
    problemas = []
    for nombre, clave in claves.items():
        valor = clave.strip()
        normalizada = valor.casefold().replace("_", "-").replace(" ", "-")
        patron_repetido = any(valor[largo:] == valor[:-largo] for largo in range(1, min(len(valor) // 2, 32) + 1))
        if len(valor.encode("utf-8")) < 32 or patron_repetido or any(
            marca.replace("_", "-") in normalizada for marca in _MARCAS_CLAVE
        ):
            problemas.append(f"{nombre} debe ser una clave aleatoria de al menos 32 bytes, sin valores de ejemplo.")
    if len(claves) == 2 and claves["SECRET_KEY"].strip() == claves["JWT_SECRET_KEY"].strip():
        problemas.append("SECRET_KEY y JWT_SECRET_KEY deben ser distintas.")
    return problemas


def _problemas_limites(config: Mapping) -> list[str]:
    problemas = []
    if config.get("RATELIMIT_ENABLED") is False:
        problemas.append("RATELIMIT_ENABLED no puede desactivarse en producción.")
    for variable in _LIMITES:
        if variable not in config:
            continue
        try:
            limites = parse_many(config[variable])
        except ValueError:
            limites = []
        if not limites or any(limite.amount <= 0 for limite in limites):
            problemas.append(f"{variable} debe indicar un límite de solicitudes positivo válido.")
    return problemas


def _problemas_produccion(config: Mapping, sin_valor: set[str]) -> list[str]:
    problemas = _problemas_de_correo(config)
    problemas.extend(_problemas_claves(config, sin_valor))
    problemas.extend(_problemas_limites(config))
    if config.get("USE_FAKE_REDIS"):
        problemas.append("USE_FAKE_REDIS no está permitido en producción; configure REDIS_URL.")
    if "DATABASE_URL" not in sin_valor and not _mysql_explicito(config["SQLALCHEMY_DATABASE_URI"].strip()):
        problemas.append("DATABASE_URL debe usar mysql+pymysql:// con una base y un host no local. Configure la CA mediante MYSQL_SSL_CA, sin opciones TLS en la URL.")
    for variable in ("REDIS_URL", "SOCKETIO_MESSAGE_QUEUE"):
        if variable not in sin_valor and config.get(variable):
            try:
                url_redis_produccion(config[variable], variable)
            except ConfiguracionIncompleta as error:
                problemas.append(str(error))
    if "CORS_ORIGINS" not in sin_valor and not all(
        _origen_https(origen.strip()) for origen in config["CORS_ORIGINS"].split(",")
    ):
        problemas.append("CORS_ORIGINS debe listar orígenes HTTPS no locales, sin comodines ni rutas.")
    if "FRONTEND_URL" not in sin_valor and not _origen_https(config["FRONTEND_URL"].strip(), permitir_barra=True):
        problemas.append("FRONTEND_URL debe ser la URL pública HTTPS del frontend, sin una ruta adicional.")
    return problemas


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
    problemas = _problemas_produccion(config, set(faltantes + con_marcador)) if entorno == "production" else []
    if faltantes or con_marcador or problemas:
        partes = list(problemas)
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
