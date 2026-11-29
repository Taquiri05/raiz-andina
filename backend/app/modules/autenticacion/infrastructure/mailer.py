"""Adaptador de correo de desarrollo del módulo dueño: Autenticación."""
import json
import logging
import smtplib
import threading
from email.message import EmailMessage

from app.core.infrastructure.transporte_tls import contexto_tls
from app.extensions import get_redis
from app.core.domain.tiempo import ahora_columna

logger = logging.getLogger(__name__)
_PREFIJO_BUZON = "dev:correos:"
_TTL_SEGUNDOS = 3600
_MAX_POR_DESTINATARIO = 20


class CorreoDesarrolloRedis:
    """Guarda correos de desarrollo en Redis; un proveedor real sustituye este puerto."""

    def enviar(self, destinatario: str, asunto: str, cuerpo: str) -> None:
        logger.info("correo (simulado) a=%s asunto=%r", destinatario, asunto)
        correo = {
            "destinatario": destinatario,
            "asunto": asunto,
            "cuerpo": cuerpo,
            "enviado_at": ahora_columna().isoformat(),
        }
        redis = get_redis()
        clave = f"{_PREFIJO_BUZON}{destinatario.lower()}"
        redis.lpush(clave, json.dumps(correo))
        redis.ltrim(clave, 0, _MAX_POR_DESTINATARIO - 1)
        redis.expire(clave, _TTL_SEGUNDOS)

    def obtener_ultimo(self, destinatario: str):
        crudo = get_redis().lindex(f"{_PREFIJO_BUZON}{destinatario.lower()}", 0)
        return json.loads(crudo) if crudo else None


class CorreoSmtp:
    """Correo real (recuperación de contraseña) por SMTP, configurado solo con variables de entorno.

    Se envía en un hilo aparte y nunca propaga un fallo: si el envío tardara o fallara solo para correos
    registrados, la respuesta de POST /auth/recuperar dejaría de ser indistinguible (HU-06 CA3).
    """

    def __init__(self, host, puerto=587, usuario=None, clave=None, usar_tls=True, remitente="", tiempo_espera=15.0,
                 fabrica=smtplib.SMTP, en_hilo=True):
        self._host, self._puerto = host, puerto
        self._usuario, self._clave = usuario, clave
        self._usar_tls, self._remitente = usar_tls, remitente
        self._tiempo_espera, self._fabrica, self._en_hilo = tiempo_espera, fabrica, en_hilo

    def enviar(self, destinatario: str, asunto: str, cuerpo: str) -> None:
        mensaje = EmailMessage()
        mensaje["From"] = self._remitente
        mensaje["To"] = destinatario
        mensaje["Subject"] = asunto
        mensaje.set_content(cuerpo)
        if self._en_hilo:
            threading.Thread(target=self._entregar, args=(mensaje,), daemon=True).start()
        else:
            self._entregar(mensaje)

    def _entregar(self, mensaje: EmailMessage) -> None:
        try:
            with self._fabrica(self._host, self._puerto, timeout=self._tiempo_espera) as servidor:
                if self._usar_tls:
                    servidor.starttls(context=contexto_tls())
                if self._usuario:
                    servidor.login(self._usuario, self._clave or "")
                servidor.send_message(mensaje)
        except (smtplib.SMTPException, OSError) as error:
            # Solo la clase del error: ni destinatario ni credenciales en el log.
            logger.error("No se pudo enviar el correo de recuperación por SMTP (%s).", error.__class__.__name__)
