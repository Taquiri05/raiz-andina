"""Máquina de estados independiente de Flask y SQLAlchemy."""

TRANSICIONES_VALIDAS = {
    "RECIBIDO": ("EN_PREPARACION", "CANCELADO"),
    "EN_PREPARACION": ("LISTO", "CANCELADO"),
    "LISTO": ("ENTREGADO", "CANCELADO"),
    "ENTREGADO": (),
    "CANCELADO": (),
}


def puede_transicionar(estado_actual: str, nuevo_estado: str) -> bool:
    """Solo admite el avance normal o una cancelación permitida."""
    return nuevo_estado in TRANSICIONES_VALIDAS.get(estado_actual, ())
