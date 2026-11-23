"""Reglas puras para mesas, disponibilidad y reservas."""
from datetime import date, datetime, time, timedelta

from app.core.domain.tiempo import formatear_hora_12h


ESTADOS_ACTIVOS = frozenset({"pendiente", "confirmada", "asistio"})
# Estados en los que el cliente todavía no llegó (candidatos a No-show).
ESTADOS_SIN_LLEGADA = frozenset({"pendiente", "confirmada"})
DURACION_RESERVA_MIN = 90
TOLERANCIA_NO_SHOW_MIN = 15
ANTICIPACION_RESERVA_MIN = 60  # RN-12: parámetro `reserva_anticipacion_min`
TRANSICIONES_VALIDAS = {
    "pendiente": frozenset({"confirmada", "cancelada"}),
    "confirmada": frozenset({"asistio", "completada", "cancelada"}),
    "asistio": frozenset({"completada"}),
    "completada": frozenset(),
    "cancelada": frozenset(),
}
CAPACIDAD_MAXIMA_MESA = 20  # tope razonable de personas por mesa (alta y edición de mesas)
CAPACIDAD_MINIMA_POR_OCASION = {
    "familiar": 4,
    "romantica": 2,
    "reunion": 6,
}


class ErrorReglaReserva(Exception):
    """Error de aplicación que puede traducirse a una respuesta HTTP."""

    def __init__(
        self,
        mensaje: str,
        status_code: int,
        *,
        campo: str | None = None,
        detalles: list[dict] | None = None,
        codigo: str | None = None,
    ) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.status_code = status_code
        self.campo = campo
        self.detalles = detalles
        self.codigo = codigo


def capacidad_requerida(num_personas: int, tipo_ocasion: str) -> int:
    """Devuelve la menor capacidad admitida para la ocasión solicitada."""
    return max(num_personas, CAPACIDAD_MINIMA_POR_OCASION.get(tipo_ocasion, num_personas))


def rango_bloqueo(fecha: date, hora: time, bloqueo_horas: int) -> tuple[datetime, datetime]:
    """Calcula el intervalo durante el que una reserva bloquea su mesa."""
    inicio = datetime.combine(fecha, hora)
    return inicio, inicio + timedelta(hours=bloqueo_horas)


def se_solapan(
    fecha: date,
    hora: time,
    bloqueo_horas: int,
    reserva_existente: dict,
) -> bool:
    """Indica si una solicitud se cruza con una reserva activa existente."""
    if reserva_existente["estado"] not in ESTADOS_ACTIVOS:
        return False
    inicio_nuevo, fin_nuevo = rango_bloqueo(fecha, hora, bloqueo_horas)
    inicio_existente, fin_existente = rango_bloqueo(
        reserva_existente["fecha"], reserva_existente["hora"], bloqueo_horas
    )
    return inicio_existente < fin_nuevo and fin_existente > inicio_nuevo


def mesa_admite(
    mesa: dict, num_personas: int, tipo_ocasion: str
) -> bool:
    """Valida que una mesa activa sea apta para la solicitud."""
    return (
        mesa.get("activo", False)
        and mesa.get("tipo_ocasion") == tipo_ocasion
        and mesa.get("capacidad", 0) >= capacidad_requerida(num_personas, tipo_ocasion)
    )


def hora_fin(fecha: date, hora: time, duracion_min: int) -> datetime:
    """Fin de la ocupación de la mesa: hora de la reserva + duración estándar."""
    return datetime.combine(fecha, hora) + timedelta(minutes=duracion_min)


def parametro_minutos(valor: object, defecto: int) -> int:
    """Convierte un parámetro configurable a minutos; lo inválido usa el defecto."""
    try:
        minutos = int(str(valor).strip())
    except (TypeError, ValueError):
        return defecto
    return minutos if minutos > 0 else defecto


def sin_llegada_vencida(reserva: dict, ahora: datetime, tolerancia_min: int) -> bool:
    """Reserva sin llegada cuya tolerancia ya pasó (se cancela como No-show)."""
    if reserva["estado"] not in ESTADOS_SIN_LLEGADA:
        return False
    limite = datetime.combine(reserva["fecha"], reserva["hora"]) + timedelta(minutes=tolerancia_min)
    return ahora > limite


def validar_marca_de_llegada(reserva: dict, ahora: datetime) -> None:
    """Asistió/No-show solo se registran el día de la reserva."""
    if reserva["fecha"] != ahora.date():
        raise ErrorReglaReserva(
            "Solo se puede registrar la llegada el día de la reserva.", 422, campo="fecha"
        )


def puede_transicionar(estado_actual: str, nuevo_estado: str) -> bool:
    """Valida una transición de estado de reserva."""
    return nuevo_estado in TRANSICIONES_VALIDAS.get(estado_actual, frozenset())


def validar_fecha_y_hora_futuras(fecha: date, hora: time, ahora: datetime) -> None:
    """Rechaza fechas pasadas y horas de hoy que ya transcurrieron."""
    if fecha < ahora.date():
        raise ErrorReglaReserva(
            "No se pueden crear reservas en fechas pasadas.", 400, campo="fecha"
        )
    if fecha == ahora.date() and hora <= ahora.time():
        raise ErrorReglaReserva(
            "La hora de reserva debe ser futura.", 400, campo="hora"
        )


def anticipacion_suficiente(fecha: date, hora: time, ahora: datetime, anticipacion_min: int) -> bool:
    """RN-12: la reserva empieza al menos `anticipacion_min` minutos después de `ahora`."""
    return datetime.combine(fecha, hora) - ahora >= timedelta(minutes=anticipacion_min)


def validar_anticipacion_minima(
    fecha: date, hora: time, ahora: datetime, anticipacion_min: int
) -> None:
    """RN-12 / HU-36 CA4: exige una anticipación mínima al reservar."""
    if not anticipacion_suficiente(fecha, hora, ahora, anticipacion_min):
        raise ErrorReglaReserva(
            f"Las reservas requieren al menos {anticipacion_min} minutos de anticipación.",
            400,
            campo="hora",
        )


def hora_dentro_del_horario(hora: time, apertura: time, cierre: time) -> bool:
    """La hora de inicio cae entre la apertura y el cierre (admite horarios que cruzan la medianoche)."""
    if apertura <= cierre:
        return apertura <= hora <= cierre
    return hora >= apertura or hora <= cierre


def validar_horario_sede(hora: time, apertura: time, cierre: time) -> None:
    """RN-12 / HU-36 CA4: solo se reserva dentro del horario de atención de la sede."""
    if not hora_dentro_del_horario(hora, apertura, cierre):
        raise ErrorReglaReserva(
            f"La sede atiende de {formatear_hora_12h(apertura)} a {formatear_hora_12h(cierre)}.", 400, campo="hora"
        )


def validar_cancelacion(
    reserva: dict, ahora: datetime, min_horas: int
) -> None:
    """Valida el estado y anticipación mínima para cancelar una reserva."""
    if reserva["estado"] in {"completada", "cancelada"}:
        raise ErrorReglaReserva(
            "La reserva no puede ser cancelada en su estado actual.", 422
        )
    fecha_hora = datetime.combine(reserva["fecha"], reserva["hora"])
    if (fecha_hora - ahora).total_seconds() < min_horas * 3600:
        raise ErrorReglaReserva(
            f"La cancelación debe realizarse con al menos {min_horas} hora(s) de anticipación.",
            422,
        )
