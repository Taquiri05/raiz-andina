"""Catálogo de parámetros del sistema: grupo, nombre legible, descripción, unidad, límites y valor por defecto.

Reglas puras (sin base de datos ni HTTP). El servidor valida cada valor contra este catálogo; la tabla `parametros` sigue
guardando solo clave y valor (texto). Una clave que no está aquí se trata como parámetro de texto del grupo «Otros».
"""
from dataclasses import dataclass
import re
from decimal import Decimal, InvalidOperation

GRUPOS = ("Pedidos", "Pagos", "Reservas", "Lista de espera", "Fidelización", "Otros")
GRUPO_FIDELIZACION = "Fidelización"


@dataclass(frozen=True)
class DefinicionParametro:
    clave: str
    grupo: str
    nombre: str
    descripcion: str
    unidad: str            # "S/", "minutos", "horas", "solicitudes", "puntos", "veces", "personas" o "" (texto)
    tipo: str              # "entero" | "decimal" | "soles" | "texto"
    minimo: str | None
    maximo: str | None
    defecto: str | None

    @property
    def solo_lectura(self) -> bool:
        """Fidelización se edita únicamente en su pestaña (coherencia entre umbrales y multiplicadores)."""
        return self.grupo == GRUPO_FIDELIZACION


def _d(clave, grupo, nombre, descripcion, unidad, tipo, minimo, maximo, defecto) -> DefinicionParametro:
    return DefinicionParametro(clave, grupo, nombre, descripcion, unidad, tipo, minimo, maximo, defecto)


CATALOGO: dict[str, DefinicionParametro] = {d.clave: d for d in (
    _d("pedido_alerta_min", "Pedidos", "Tiempo para avisar un pedido demorado",
       "Minutos que un pedido puede esperar antes de avisar a la sede. Si lo subes, los avisos llegan más tarde; si lo bajas, más seguido.",
       "minutos", "entero", "1", "120", "15"),
    _d("tiempo_prep_promedio_min", "Pedidos", "Tiempo promedio de preparación",
       "Base del tiempo estimado que ve el cliente. Si lo subes, las promesas de entrega son más largas; si lo bajas, más cortas.",
       "minutos", "entero", "1", "120", "15"),
    _d("tiempo_delivery_min", "Pedidos", "Tiempo estimado de delivery",
       "Minutos que se suman al estimado de un pedido a domicilio. Si lo subes, el cliente espera más tiempo en pantalla.",
       "minutos", "entero", "1", "120", "20"),
    _d("pedido_incremento_min_por_cola", "Pedidos", "Minutos extra por pedido en cola",
       "Minutos que se suman al estimado por cada pedido que ya está en cocina. Si lo subes, una cocina ocupada promete más tiempo.",
       "minutos", "entero", "0", "30", "3"),
    _d("costo_delivery_fijo", "Pedidos", "Costo fijo de delivery",
       "Monto que se cobra por llevar un pedido a domicilio. Si lo subes, cada delivery cuesta más al cliente.",
       "S/", "soles", "0", "50", "5.00"),
    _d("pedido_pago_expira_min", "Pagos", "Vigencia del pago pendiente",
       "Minutos que un pedido espera su pago antes de cancelarse solo. Si lo subes, el cliente tiene más tiempo; si lo bajas, se liberan antes los pedidos sin pagar.",
       "minutos", "entero", "5", "240", "30"),
    _d("pago_conciliacion_min", "Pagos", "Tiempo para conciliar un pago",
       "Minutos que pasan antes de revisar con la pasarela un pago sin respuesta. Si lo bajas, se detectan antes los pagos atascados.",
       "minutos", "entero", "1", "60", "5"),
    _d("reserva_duracion_min", "Reservas", "Duración de una reserva",
       "Tiempo que se considera ocupada una mesa reservada. Si lo subes, caben menos reservas por mesa y por día.",
       "minutos", "entero", "30", "300", "90"),
    _d("reserva_tolerancia_min", "Reservas", "Tolerancia de llegada a reserva",
       "Minutos de espera tras la hora reservada antes de poder marcar la reserva como no asistida. Si lo subes, se espera más al cliente.",
       "minutos", "entero", "0", "60", "15"),
    _d("reserva_anticipacion_min", "Reservas", "Anticipación mínima para reservar",
       "Minutos antes de la hora de la reserva en que el cliente aún puede pedirla. Si lo subes, hay que reservar con más tiempo.",
       "minutos", "entero", "0", "1440", "60"),
    _d("bloqueo_reserva_horas", "Reservas", "Horas que una reserva bloquea la mesa",
       "Franja que una reserva reserva en su mesa para evitar solapamientos. Si lo subes, se aceptan menos reservas seguidas en la misma mesa.",
       "horas", "entero", "1", "6", "2"),
    _d("cancelacion_min_horas", "Reservas", "Anticipación mínima para cancelar",
       "Horas antes de la reserva hasta las que el cliente puede cancelarla. Si lo subes, el cliente tiene que cancelar con más tiempo.",
       "horas", "entero", "0", "48", "1"),
    _d("max_personas_reserva", "Reservas", "Máximo de personas por reserva",
       "Cantidad más alta de comensales que se acepta en una sola reserva. Si lo bajas, los grupos grandes tendrán que llamar a la sede.",
       "personas", "entero", "1", "50", "10"),
    _d("lista_espera_ventana_min", "Lista de espera", "Ventana para avisar un turno",
       "Minutos que tiene una persona para confirmar cuando se libera una mesa. Si lo subes, la mesa queda retenida más tiempo.",
       "minutos", "entero", "1", "120", "15"),
    _d("lista_espera_max_activas", "Lista de espera", "Máximo de solicitudes activas",
       "Solicitudes de lista de espera que una misma persona puede tener a la vez. Si lo subes, una persona puede apuntarse a más franjas.",
       "solicitudes", "entero", "1", "10", "3"),
    _d("puntos_por_sol", "Fidelización", "Puntos por cada S/ 1.00",
       "Puntos que gana el cliente por cada sol pagado, antes del multiplicador de su nivel.",
       "puntos", "decimal", "0.01", "100", "1"),
    _d("nivel_plata_min", "Fidelización", "Puntos mínimos para nivel Plata",
       "Puntos de los últimos 12 meses necesarios para llegar a Plata.",
       "puntos", "entero", "1", "100000", "500"),
    _d("nivel_oro_min", "Fidelización", "Puntos mínimos para nivel Oro",
       "Puntos de los últimos 12 meses necesarios para llegar a Oro; debe superar al umbral de Plata.",
       "puntos", "entero", "2", "1000000", "1500"),
    _d("multiplicador_plata", "Fidelización", "Multiplicador de puntos nivel Plata",
       "Veces que se multiplican los puntos ganados por un cliente de nivel Plata.",
       "veces", "decimal", "1", "5", "1.25"),
    _d("multiplicador_oro", "Fidelización", "Multiplicador de puntos nivel Oro",
       "Veces que se multiplican los puntos ganados por un cliente de nivel Oro.",
       "veces", "decimal", "1", "5", "1.5"),
)}

PLURAL = {"minutos": "minutos", "horas": "horas", "solicitudes": "solicitudes", "puntos": "puntos", "veces": "veces", "personas": "personas"}
SINGULAR = {"minutos": "minuto", "horas": "hora", "solicitudes": "solicitud", "puntos": "punto", "veces": "vez", "personas": "persona"}


def definicion_de(clave: str, descripcion_guardada: str | None = None) -> DefinicionParametro:
    """Definición del catálogo, o una de texto en «Otros» para una clave desconocida."""
    conocida = CATALOGO.get(clave)
    if conocida:
        return conocida
    nombre = clave.replace("_", " ").capitalize()
    return DefinicionParametro(clave, "Otros", nombre, descripcion_guardada or "Parámetro de configuración.", "", "texto", None, None, None)


def _formato(valor: str, definicion: DefinicionParametro) -> str:
    """«S/ 50.00», «120 minutos», «1 hora» (singular y plural correctos)."""
    if definicion.tipo == "soles":
        return f"S/ {Decimal(valor):.2f}"
    numero = format(Decimal(valor).normalize(), "f")
    if not definicion.unidad:
        return numero
    nombre = SINGULAR[definicion.unidad] if Decimal(valor) == 1 else PLURAL[definicion.unidad]
    return f"{numero} {nombre}"


def rango_legible(definicion: DefinicionParametro) -> str:
    if definicion.tipo == "soles":
        return f"entre {_formato(definicion.minimo, definicion)} y {_formato(definicion.maximo, definicion)}"
    minimo = format(Decimal(definicion.minimo).normalize(), "f")
    return f"entre {minimo} y {_formato(definicion.maximo, definicion)}"      # «entre 1 y 120 minutos»


def validar_valor_numerico(definicion: DefinicionParametro, valor: str) -> str | None:
    """Devuelve el valor normalizado, o None si no es válido o queda fuera de rango (el llamador arma el mensaje)."""
    texto = valor.strip().replace(",", ".")
    if not re.fullmatch(r"\d+(\.\d+)?", texto):
        return None
    try:
        numero = Decimal(texto)
    except InvalidOperation:
        return None
    if not numero.is_finite():
        return None
    if definicion.tipo == "entero":
        if numero != numero.to_integral_value():
            return None
        numero = numero.to_integral_value()
    elif definicion.tipo == "soles":
        if numero != numero.quantize(Decimal("0.01")):
            return None
    elif numero != numero.quantize(Decimal("0.01")):
        return None
    if numero < Decimal(definicion.minimo) or numero > Decimal(definicion.maximo):
        return None
    if definicion.tipo == "soles":
        return f"{numero:.2f}"
    return format(numero.normalize(), "f")


def mensaje_valor_invalido(definicion: DefinicionParametro) -> str:
    if definicion.tipo == "entero":
        return f"Ingresa un número entero {rango_legible(definicion)}."
    if definicion.tipo == "soles":
        return f"Ingresa un monto en soles {rango_legible(definicion)}, con hasta 2 decimales."
    return f"Ingresa un número {rango_legible(definicion)}, con hasta 2 decimales."
