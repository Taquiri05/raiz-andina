"""Reglas puras de la lista de espera de reservas (HU-38, RF-RES-05).

Sin Flask, SQLAlchemy ni otros módulos. La franja de una entrada es el mismo intervalo que una
reserva bloquea en su mesa: [hora, hora + bloqueo_reserva_horas). Las funciones de solapamiento
reproducen `se_solapan` de Reservas (un test las compara), porque el dominio no puede importar
el dominio de otro módulo.
"""
import hashlib
import hmac
import re
import secrets
from datetime import date, datetime, time, timedelta
from typing import Any, Iterable, Mapping, Sequence

ESPERANDO = "ESPERANDO"
NOTIFICADO = "NOTIFICADO"
CONVERTIDA = "CONVERTIDA"
EXPIRADA = "EXPIRADA"
CANCELADA = "CANCELADA"
ESTADOS_ACTIVOS = frozenset({ESPERANDO, NOTIFICADO})

VENTANA_MIN_DEFECTO = 15
MAX_ACTIVAS_DEFECTO = 3

SEDE_INACTIVA = "SEDE_INACTIVA"
SEDE_NO_ENCONTRADA = "SEDE_NO_ENCONTRADA"
HAY_DISPONIBILIDAD = "HAY_DISPONIBILIDAD"
SIN_MESA_ADECUADA = "SIN_MESA_ADECUADA"
FUERA_DE_HORARIO = "FUERA_DE_HORARIO"
ANTICIPACION_INSUFICIENTE = "ANTICIPACION_INSUFICIENTE"
LISTA_ESPERA_DUPLICADA = "LISTA_ESPERA_DUPLICADA"
LIMITE_LISTA_ESPERA = "LIMITE_LISTA_ESPERA"
LISTA_ESPERA_NO_ENCONTRADA = "LISTA_ESPERA_NO_ENCONTRADA"


class ErrorListaEspera(Exception):
    """Error de negocio con código HTTP y un código estable para el cliente."""

    def __init__(self, mensaje: str, status_code: int, codigo: str, campo: str | None = None):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.status_code = status_code
        self.codigo = codigo
        self.campo = campo


# --- errores (una sola definición de texto y código por caso) -----------------------------------

def sede_inactiva() -> ErrorListaEspera:
    # Misma redacción y código que Pedidos; son dos definiciones a unificar con el formato de error común.
    return ErrorListaEspera("Esa sede ya no está disponible.", 409, SEDE_INACTIVA)


def sede_no_encontrada() -> ErrorListaEspera:
    return ErrorListaEspera("Sede no disponible.", 404, SEDE_NO_ENCONTRADA, campo="sede_id")


def hay_disponibilidad() -> ErrorListaEspera:
    return ErrorListaEspera(
        "Hay mesas disponibles para ese horario: puedes reservar ahora.", 409, HAY_DISPONIBILIDAD
    )


def sin_mesa_adecuada() -> ErrorListaEspera:
    return ErrorListaEspera(
        "La sede no tiene una mesa adecuada para esa cantidad de personas y tipo de ocasión.",
        422,
        SIN_MESA_ADECUADA,
    )


def duplicada() -> ErrorListaEspera:
    return ErrorListaEspera(
        "Ya estás en la lista de espera para esa sede, fecha y hora.", 409, LISTA_ESPERA_DUPLICADA
    )


def limite_alcanzado(maximo: int) -> ErrorListaEspera:
    return ErrorListaEspera(
        f"Solo puedes estar en {maximo} listas de espera a la vez. Sal de alguna para anotarte en otra.",
        409,
        LIMITE_LISTA_ESPERA,
    )


def no_encontrada() -> ErrorListaEspera:
    """404 único: inexistente, ajena o con token inválido no se distinguen."""
    return ErrorListaEspera("Entrada de lista de espera no encontrada.", 404, LISTA_ESPERA_NO_ENCONTRADA)


# --- identidad y token ----------------------------------------------------------------------------

def normalizar_contacto(contacto: str | None) -> str | None:
    """Identidad del invitado: el teléfono sin espacios, guiones, puntos ni paréntesis."""
    if contacto is None:
        return None
    return re.sub(r"[\s\-.()]", "", contacto)


def generar_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def token_valido(token: str | None, token_hash: str | None) -> bool:
    if not token or not token_hash:
        return False
    return hmac.compare_digest(hash_token(token), token_hash)


# --- franjas e invariante --------------------------------------------------------------------------

def franja(fecha: date, hora: time, bloqueo_min: int) -> tuple[datetime, datetime]:
    inicio = datetime.combine(fecha, hora)
    return inicio, inicio + timedelta(minutes=bloqueo_min)


def franjas_se_solapan(
    fecha_a: date, hora_a: time, fecha_b: date, hora_b: time, bloqueo_min: int
) -> bool:
    """Dos franjas compiten solo si sus intervalos se solapan (el contacto exacto no cuenta)."""
    inicio_a, fin_a = franja(fecha_a, hora_a, bloqueo_min)
    inicio_b, fin_b = franja(fecha_b, hora_b, bloqueo_min)
    return inicio_b < fin_a and fin_b > inicio_a


def notificacion_vigente(notificado_at: datetime | None, ahora: datetime, ventana_min: int) -> bool:
    """NOTIFICADO con la ventana aún sin vencer."""
    return notificado_at is not None and ahora < notificado_at + timedelta(minutes=ventana_min)


def ordenar_fifo(entradas: Iterable[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """Orden de atención: por creación y, si empatan, por id."""
    return sorted(entradas, key=lambda e: (e["created_at"], e["id"]))


def contar_vigentes_solapadas(
    entrada: Mapping[str, Any],
    notificadas: Sequence[Mapping[str, Any]],
    ahora: datetime,
    ventana_min: int,
    bloqueo_min: int,
) -> int:
    """Entradas NOTIFICADO vigentes que compiten por la franja de `entrada`.

    Es una aproximación conservadora: cuenta todas las vigentes solapadas sin distinguir
    tamaños de mesa, de modo que nunca se avisa a más personas que mesas libres.
    """
    return sum(
        1
        for otra in notificadas
        if otra["id"] != entrada["id"]
        and notificacion_vigente(otra["notificado_at"], ahora, ventana_min)
        and franjas_se_solapan(entrada["fecha"], entrada["hora"], otra["fecha"], otra["hora"], bloqueo_min)
    )


def puede_notificar(mesas_libres: int, vigentes_solapadas: int) -> bool:
    """INVARIANTE: se avisa solo si hay más mesas libres en la franja que avisos vigentes compitiendo."""
    return mesas_libres > vigentes_solapadas


def anticipacion_vencida(fecha: date, hora: time, ahora: datetime, anticipacion_min: int) -> bool:
    """Ya no admite reserva: faltan menos de `anticipacion_min` minutos (o ya pasó)."""
    return datetime.combine(fecha, hora) - ahora < timedelta(minutes=anticipacion_min)


def posicion_en_cola(
    entrada: Mapping[str, Any], esperando: Sequence[Mapping[str, Any]], bloqueo_min: int
) -> int | None:
    """Lugar entre las ESPERANDO de la misma sede y fecha con franja solapada (1 = la primera)."""
    if entrada["estado"] != ESPERANDO:
        return None
    competidoras = [
        e
        for e in esperando
        if e["id"] == entrada["id"]
        or franjas_se_solapan(entrada["fecha"], entrada["hora"], e["fecha"], e["hora"], bloqueo_min)
    ]
    ordenadas = ordenar_fifo(competidoras)
    return next((i for i, e in enumerate(ordenadas, start=1) if e["id"] == entrada["id"]), None)


def parametro_entero(valor: object, defecto: int) -> int:
    try:
        numero = int(str(valor).strip())
    except (TypeError, ValueError):
        return defecto
    return numero if numero > 0 else defecto
