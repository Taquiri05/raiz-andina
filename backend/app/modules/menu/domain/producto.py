"""Reglas de disponibilidad de un producto, sin dependencias técnicas."""


def disponibilidad_producto(*, activo: bool, agotado_manual: bool, agotado_auto: bool) -> bool:
    """Indica si un producto puede aparecer como disponible para pedir."""
    return activo and not agotado_manual and not agotado_auto
