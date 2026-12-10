"""Regla única de sede activa para Pedidos (HU-48 CA2): la usan crear pedido y repetir pedido."""
from .errores import ErrorPedidos

SEDE_TAKEAWAY = 1
SEDE_INACTIVA = "SEDE_INACTIVA"
MENSAJE_SEDE_INACTIVA = "Esa sede ya no está disponible."


def sede_inactiva() -> ErrorPedidos:
    """409 con el código SEDE_INACTIVA; no ofrece otra sede."""
    return ErrorPedidos(MENSAJE_SEDE_INACTIVA, 409, SEDE_INACTIVA)


def exigir_sede_activa(activa: bool | None) -> None:
    """Rechaza una sede desactivada. `None` (la sede no existe) no se decide aquí:
    cada flujo conserva su comportamiento actual para ese caso."""
    if activa is False:
        raise sede_inactiva()
