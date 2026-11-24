"""Campos Marshmallow para formatos peruanos: validan y guardan el valor normalizado."""
from marshmallow import ValidationError, fields

from app.core.domain.peru import (
    MENSAJE_CELULAR,
    MENSAJE_DNI,
    MENSAJE_RUC,
    MENSAJE_TELEFONO_SEDE,
    normalizar_celular,
    normalizar_dni,
    normalizar_ruc,
    normalizar_telefono_sede,
)


class _CampoNormalizado(fields.Str):
    normalizador = staticmethod(lambda valor: valor)
    mensaje = "Valor inválido."

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("error_messages", {}).setdefault("invalid", self.mensaje)
        super().__init__(*args, **kwargs)

    def _deserialize(self, value, attr, data, **kwargs):
        texto = super()._deserialize(value, attr, data, **kwargs)
        if not texto.strip() and self.allow_none:
            return None
        normalizado = self.normalizador(texto)
        if normalizado is None:
            raise ValidationError(self.mensaje)
        return normalizado


class CelularPeru(_CampoNormalizado):
    normalizador = staticmethod(normalizar_celular)
    mensaje = MENSAJE_CELULAR


class TelefonoSedePeru(_CampoNormalizado):
    normalizador = staticmethod(normalizar_telefono_sede)
    mensaje = MENSAJE_TELEFONO_SEDE


class DniPeru(_CampoNormalizado):
    normalizador = staticmethod(normalizar_dni)
    mensaje = MENSAJE_DNI


class RucPeru(_CampoNormalizado):
    normalizador = staticmethod(normalizar_ruc)
    mensaje = MENSAJE_RUC
