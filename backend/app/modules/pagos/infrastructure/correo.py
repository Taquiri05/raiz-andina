"""Adaptadores del puerto EnviadorCorreo, elegidos con MAIL_BACKEND: archivo | smtp | memoria."""
import logging
import smtplib
import uuid
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Callable

from app.core.infrastructure.transporte_tls import contexto_tls
from app.modules.pagos.application.comprobante import AdjuntoCorreo, ErrorEnvioCorreo

logger = logging.getLogger(__name__)
REMITENTE_POR_DEFECTO = "Raíz Andina <no-responder@raizandina.pe>"


def _mensaje(remitente: str, destinatario: str, asunto: str, cuerpo: str, adjunto: AdjuntoCorreo | None) -> EmailMessage:
    mensaje = EmailMessage()
    mensaje["From"] = remitente
    mensaje["To"] = destinatario
    mensaje["Subject"] = asunto
    mensaje.set_content(cuerpo)
    if adjunto is not None:
        principal, _, sub = adjunto.tipo.partition("/")
        mensaje.add_attachment(adjunto.contenido, maintype=principal, subtype=sub or "octet-stream", filename=adjunto.nombre)
    return mensaje


class EnviadorCorreoMemoria:
    """Pruebas: guarda los mensajes en una lista; sin red ni disco. `fallos` simula errores del proveedor."""

    def __init__(self) -> None:
        self.enviados: list[dict] = []
        self.fallos_pendientes = 0

    def enviar(self, destinatario, asunto, cuerpo, adjunto=None) -> None:
        if self.fallos_pendientes > 0:
            self.fallos_pendientes -= 1
            raise ErrorEnvioCorreo("fallo simulado del proveedor de correo")
        self.enviados.append({"destinatario": destinatario, "asunto": asunto, "cuerpo": cuerpo, "adjunto": adjunto})


class EnviadorCorreoArchivo:
    """Desarrollo: un .eml por mensaje en una carpeta ignorada por git. Conserva solo los `maximo` más recientes."""

    def __init__(self, carpeta: str | Path, maximo: int = 200, remitente: str = REMITENTE_POR_DEFECTO) -> None:
        self._carpeta = Path(carpeta)
        self._maximo = max(1, int(maximo))
        self._remitente = remitente

    def enviar(self, destinatario, asunto, cuerpo, adjunto=None) -> None:
        try:
            self._carpeta.mkdir(parents=True, exist_ok=True)
            marca = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            destino = self._carpeta / f"{marca}-{uuid.uuid4().hex[:6]}.eml"
            destino.write_bytes(bytes(_mensaje(self._remitente, destinatario, asunto, cuerpo, adjunto)))
            self._aplicar_retencion()
        except OSError as error:
            raise ErrorEnvioCorreo(f"No se pudo escribir el correo en {self._carpeta}: {error}") from error

    def _aplicar_retencion(self) -> None:
        archivos = sorted(self._carpeta.glob("*.eml"), key=lambda p: (p.stat().st_mtime, p.name))
        for antiguo in archivos[: max(0, len(archivos) - self._maximo)]:
            try:
                antiguo.unlink()
            except OSError:
                logger.warning("No se pudo borrar el correo antiguo %s", antiguo)


class EnviadorCorreoSmtp:
    """Mailpit local (localhost:1025) o el SMTP real de la Fase 4. Usa solo la biblioteca estándar."""

    def __init__(
        self,
        host: str,
        puerto: int = 587,
        usuario: str | None = None,
        clave: str | None = None,
        usar_tls: bool = True,
        remitente: str = REMITENTE_POR_DEFECTO,
        fabrica: Callable[..., smtplib.SMTP] = smtplib.SMTP,
        tiempo_espera: float = 15.0,
    ) -> None:
        self._host, self._puerto = host, puerto
        self._usuario, self._clave = usuario, clave
        self._usar_tls, self._remitente = usar_tls, remitente
        self._fabrica, self._espera = fabrica, tiempo_espera

    def enviar(self, destinatario, asunto, cuerpo, adjunto=None) -> None:
        mensaje = _mensaje(self._remitente, destinatario, asunto, cuerpo, adjunto)
        try:
            with self._fabrica(self._host, self._puerto, timeout=self._espera) as servidor:
                if self._usar_tls:
                    servidor.starttls(context=contexto_tls())
                if self._usuario:
                    servidor.login(self._usuario, self._clave or "")
                servidor.send_message(mensaje)
        except (smtplib.SMTPException, OSError) as error:
            raise ErrorEnvioCorreo(f"Falló el envío SMTP: {error.__class__.__name__}") from None
