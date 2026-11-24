"""Códigos públicos legibles: alfabeto sin caracteres ambiguos (sin 0/O ni 1/I/L) compartido por pedidos y reservas."""
import secrets

ALFABETO_CODIGO = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # 31 símbolos
PREFIJO_RESERVA = "RES-"
LARGO_SUFIJO_RESERVA = 4  # 31^4 = 923 521 combinaciones
INTENTOS_CODIGO_RESERVA = 30  # sorteos máximos ante colisiones


def generar_codigo_reserva() -> str:
    """Código de confirmación de una reserva: «RES-» + 4 caracteres (p. ej. RES-K7M2). La unicidad la garantiza quien lo guarda."""
    return PREFIJO_RESERVA + "".join(secrets.choice(ALFABETO_CODIGO) for _ in range(LARGO_SUFIJO_RESERVA))
