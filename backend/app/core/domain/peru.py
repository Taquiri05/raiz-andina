"""Formatos de identificación y contacto de Perú (funciones puras, sin framework).

Celular: 9 dígitos que empiezan con 9; se acepta el prefijo +51 / 51 / 0051 y los
separadores habituales, y siempre se guarda normalizado a 9 dígitos.
DNI: 8 dígitos. RUC: 11 dígitos (empieza con 10, 15, 16, 17 o 20).
"""
import re

MENSAJE_CELULAR = "Ingresa un celular peruano de 9 dígitos que empiece con 9 (ej. 987 654 321)."
MENSAJE_TELEFONO_SEDE = (
    "Ingresa un celular de 9 dígitos que empiece con 9 (ej. 987 654 321) o un fijo con código de ciudad (ej. 066 312 345)."
)
MENSAJE_DNI = "El DNI debe tener exactamente 8 dígitos."
MENSAJE_RUC = "El RUC debe tener exactamente 11 dígitos y empezar con 10, 15, 16, 17 o 20."

_SEPARADORES = re.compile(r"[\s\-.()]")
_CELULAR = re.compile(r"^9\d{8}$")
_FIJO = re.compile(r"^0[1-8]\d{7}$")
_RUC = re.compile(r"^(10|15|16|17|20)\d{9}$")


def _sin_prefijo_pais(digitos: str) -> str:
    for prefijo in ("0051", "51"):
        # "51" solo es prefijo si deja 9 dígitos (un celular nacional nunca empieza con 5).
        if digitos.startswith(prefijo) and len(digitos) - len(prefijo) in (8, 9):
            return digitos[len(prefijo):]
    return digitos


def _limpiar(valor: str | None) -> str:
    if valor is None:
        return ""
    texto = _SEPARADORES.sub("", str(valor).strip())
    if texto.startswith("+"):
        texto = texto[1:]
    return texto if texto.isdigit() else ""


def normalizar_celular(valor: str | None) -> str | None:
    """Devuelve el celular como 9 dígitos, o None si no es un celular peruano válido."""
    digitos = _sin_prefijo_pais(_limpiar(valor))
    return digitos if _CELULAR.match(digitos) else None


def normalizar_telefono_sede(valor: str | None) -> str | None:
    """Celular (9 dígitos) o fijo con código de ciudad (0 + 8 dígitos, ej. 066312345)."""
    digitos = _sin_prefijo_pais(_limpiar(valor))
    if _CELULAR.match(digitos):
        return digitos
    if re.match(r"^[1-8]\d{7}$", digitos):  # fijo escrito sin el 0 inicial
        digitos = "0" + digitos
    return digitos if _FIJO.match(digitos) else None


def normalizar_dni(valor: str | None) -> str | None:
    digitos = _limpiar(valor)
    return digitos if re.match(r"^\d{8}$", digitos) else None


def normalizar_ruc(valor: str | None) -> str | None:
    digitos = _limpiar(valor)
    return digitos if _RUC.match(digitos) else None
