"""Nombre corto del cliente para el tablero de cocina (KDS): «Juan P.»."""
from typing import Optional


def nombre_corto_cliente(nombre: Optional[str]) -> Optional[str]:
    """
    Nombre y primera letra del apellido con punto. Con dos palabras, el apellido es la última;
    con tres o más se toma la penúltima (apellido paterno en «Nombre Paterno Materno»).
    Una sola palabra se devuelve tal cual; sin nombre, `None`. Nunca incluye otros datos del cliente.
    """
    palabras = (nombre or "").split()
    if not palabras:
        return None
    primero = palabras[0][:20].capitalize()
    if len(palabras) == 1:
        return primero
    apellido = palabras[-1] if len(palabras) == 2 else palabras[-2]
    return f"{primero} {apellido[0].upper()}."
