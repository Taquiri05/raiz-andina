"""Reloj y generador seguros de infraestructura."""
import secrets
import time
from datetime import datetime
from app.core.domain.tiempo import ahora_columna


class RelojSistema:
    def ahora(self) -> datetime:
        return ahora_columna()

    def monotonic(self) -> float:
        return time.monotonic()

    def dormir(self, segundos: float) -> None:
        time.sleep(segundos)


class GeneradorTokenSeguro:
    def generar(self) -> str:
        return secrets.token_urlsafe(32)
