"""Adaptador del puerto `MarcadorConversion` de Reservas (HU-38): marca CONVERTIDA en su transacción."""
from app.modules.lista_espera.application.service import ServicioListaEspera


class MarcadorConversionListaEspera:
    def __init__(self, servicio: ServicioListaEspera) -> None:
        self._servicio = servicio

    def marcar_convertida(self, **datos) -> list[dict]:
        return self._servicio.convertir_en_transaccion(**datos)
