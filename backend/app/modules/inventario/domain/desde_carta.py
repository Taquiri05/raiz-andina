"""Reglas puras de «Agregar desde la carta» para productos que se venden tal cual o preparados en litros."""
import re
from decimal import Decimal

from .catalogo import normalizar_nombre

CATEGORIA_BEBIDAS = "Bebidas"

# Si el nombre contiene alguna de estas palabras, se propone medir el insumo en litros (bebida preparada).
_PALABRAS_LITROS = ("chicha", "maracuya", "limonada", "refresco", "jugo", "emoliente")

_CANTIDAD_VASO = Decimal("0.250")
_CANTIDAD_JARRA = Decimal("1.000")
_CANTIDAD_UNIDAD = Decimal("1.000")

_PARENTESIS = re.compile(r"\([^)]*\)")
_TAMANO_FINAL = re.compile(r"\s*[-–]?\s*\b(vaso|jarra|jarrita)\b.*$", re.IGNORECASE)
_TAMANO_INICIAL = re.compile(r"^\s*(vaso|jarra|jarrita)\s+de\s+", re.IGNORECASE)


def unidad_sugerida(nombre: str) -> str:
    """«L» para chicha, maracuyá, limonada, refresco, jugo o emoliente; «UNIDAD» en los demás casos."""
    texto = normalizar_nombre(nombre)
    return "L" if any(palabra in texto for palabra in _PALABRAS_LITROS) else "UNIDAD"


def nombre_insumo(nombre: str, unidad: str) -> str:
    """En unidad, el nombre exacto del producto; en litros, el nombre sin tamaño para que vaso y jarra compartan insumo."""
    limpio = " ".join(nombre.split())
    if unidad != "L":
        return limpio
    base = _PARENTESIS.sub(" ", limpio)
    base = _TAMANO_INICIAL.sub("", base)
    base = _TAMANO_FINAL.sub("", base)
    base = " ".join(base.split()).strip(" -–")
    return base or limpio


def cantidad_receta_sugerida(nombre: str, unidad: str) -> Decimal:
    """Unidad: 1. Litros: vaso 0.25, jarra 1 y, si el nombre no dice el tamaño, 0.25."""
    if unidad != "L":
        return _CANTIDAD_UNIDAD
    texto = normalizar_nombre(nombre)
    if "jarra" in texto:
        return _CANTIDAD_JARRA
    return _CANTIDAD_VASO
