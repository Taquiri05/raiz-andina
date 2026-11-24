"""Excepciones de dominio del backend."""
from typing import Optional


class ServiceError(Exception):
    """Excepción base para errores de la capa de servicios."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        campo: Optional[str] = None,
        detalles: Optional[list] = None,
        codigo: Optional[str] = None,
    ):
        self.message = message
        # Código estable opcional para el cliente (p. ej. METODO_NO_REEMBOLSABLE).
        self.codigo = codigo
        self.status_code = status_code
        self.campo = campo
        # Lista opcional de problemas puntuales (ej. qué productos no están
        # disponibles al confirmar un pedido, RF-PED-01) para que el cliente
        # no tenga que adivinar cuál falló.
        self.detalles = detalles
        super().__init__(message)
