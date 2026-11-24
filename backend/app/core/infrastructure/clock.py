"""Implementación de producción del puerto de reloj."""
from datetime import datetime

from app.core.domain.tiempo import ahora_lima


class SystemClock:
    """Reloj de pared en America/Lima, sin depender de la zona del servidor."""

    def now(self) -> datetime:
        return ahora_lima()
