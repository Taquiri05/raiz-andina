"""Puerto de tiempo para casos de uso deterministas."""
from datetime import datetime
from typing import Protocol


class Clock(Protocol):
    """Entrega el instante actual sin acoplar el dominio al reloj del sistema."""

    def now(self) -> datetime:
        """Retorna la fecha/hora actual del contexto de ejecución."""
