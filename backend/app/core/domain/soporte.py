"""Errores y contratos puros de las ayudas exclusivas de desarrollo."""


class ErrorSoporteDesarrollo(Exception):
    def __init__(self, mensaje: str, status_code: int) -> None:
        self.mensaje = mensaje
        self.status_code = status_code
        super().__init__(mensaje)
