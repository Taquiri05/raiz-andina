"""Adaptador de `ConsultaReservas` sobre el módulo Reservas (reutiliza su lógica de disponibilidad)."""
from datetime import date, time

from app.modules.lista_espera.domain import reglas as r
from app.modules.reservas.bootstrap import crear_servicio_reservas
from app.modules.reservas.domain.reglas import ErrorReglaReserva


class ReservasPorPuerto:
    def _servicio(self):
        # Se resuelve en cada uso (no en el constructor): Reservas y Lista de espera se construyen mutuamente.
        return crear_servicio_reservas()

    def contar_mesas_disponibles(
        self, sede_id: int, fecha: date, hora: time, num_personas: int, tipo_ocasion: str
    ) -> int:
        return self._servicio().contar_mesas_disponibles(sede_id, fecha, hora, num_personas, tipo_ocasion)

    def existe_mesa_adecuada(self, sede_id: int, num_personas: int, tipo_ocasion: str) -> bool:
        return self._servicio().existe_mesa_adecuada(sede_id, num_personas, tipo_ocasion)

    def bloqueo_minutos(self) -> int:
        return self._servicio().bloqueo_minutos()

    def anticipacion_minutos(self) -> int:
        return self._servicio().anticipacion_minutos()

    def validar_horario(self, sede_id: int, hora: time) -> None:
        try:
            self._servicio().validar_horario(sede_id, hora)
        except ErrorReglaReserva as error:  # mismo estado HTTP, texto y campo que reservar
            raise r.ErrorListaEspera(
                error.mensaje, error.status_code, r.FUERA_DE_HORARIO, campo=error.campo
            ) from error

    def validar_anticipacion(self, fecha: date, hora: time) -> None:
        try:
            self._servicio().validar_anticipacion(fecha, hora)
        except ErrorReglaReserva as error:
            raise r.ErrorListaEspera(
                error.mensaje, error.status_code, r.ANTICIPACION_INSUFICIENTE, campo=error.campo
            ) from error
