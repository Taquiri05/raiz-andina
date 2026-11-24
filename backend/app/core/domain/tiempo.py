"""Reloj de negocio: America/Lima, independiente de la zona del servidor.

Convención única del sistema: las columnas DateTime guardan la hora de pared
de Lima sin tzinfo (``ahora_columna``). Los casos de uso que necesitan un
instante con zona usan el puerto ``Clock`` (``ahora_lima``) y lo convierten
con ``a_columna`` solo al comparar o persistir.
"""
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

ZONA_LIMA = ZoneInfo("America/Lima")


def ahora_lima() -> datetime:
    """Instante actual con zona America/Lima."""
    return datetime.now(ZONA_LIMA)


def a_columna(instante: datetime) -> datetime:
    """Convierte a la hora de pared de Lima sin tzinfo; un valor naïve se respeta."""
    if instante.tzinfo is None:
        return instante
    return instante.astimezone(ZONA_LIMA).replace(tzinfo=None)


def ahora_columna() -> datetime:
    """Hora de pared de Lima sin tzinfo: la convención de las columnas DateTime."""
    return a_columna(ahora_lima())


def hoy_lima() -> date:
    return ahora_lima().date()


# --- Presentación en 12 horas (solo texto para personas; los datos siguen en ISO / 24 h) ----------------
def formatear_hora_12h(valor: time | datetime, con_segundos: bool = False) -> str:
    """«9:05 p. m.»: 00:00 -> «12:00 a. m.», 12:00 -> «12:00 p. m.». Un instante con zona se muestra en Lima."""
    if isinstance(valor, datetime):
        valor = a_columna(valor).time()
    hora, minuto = valor.hour, valor.minute
    sufijo = "p. m." if hora >= 12 else "a. m."
    hora_12 = 12 if hora % 12 == 0 else hora % 12
    segundos = f":{valor.second:02d}" if con_segundos else ""
    return f"{hora_12}:{minuto:02d}{segundos} {sufijo}"


def formatear_fecha_hora_12h(valor: datetime, con_segundos: bool = False) -> str:
    """«09/11/2026, 9:05 p. m.» en hora de Lima (un instante con zona se convierte antes)."""
    local = a_columna(valor)
    return f"{local:%d/%m/%Y}, {formatear_hora_12h(local, con_segundos)}"
