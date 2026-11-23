"""Fachada compatible del correo de desarrollo, propiedad de Autenticación."""
from app.modules.autenticacion.bootstrap import obtener_correo_desarrollo


def enviar_correo(destinatario: str, asunto: str, cuerpo: str) -> None:
    return obtener_correo_desarrollo().enviar(destinatario, asunto, cuerpo)


def obtener_ultimo_correo(destinatario: str):
    return obtener_correo_desarrollo().obtener_ultimo(destinatario)
