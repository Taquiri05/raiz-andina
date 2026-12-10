"""Reglas puras del asistente público."""
from datetime import date
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher


class MensajePrivado(ValueError):
    pass


PATRON_PRIVADO = re.compile(
    r"\b(?:dni|pasaporte|contrase(?:ña|na)|password|api[ _-]?key|access[ _-]?token|bearer|cvv|pin|otp|ruc|"
    r"mi\s+(?:pedido|reserva|cuenta|tel[eé]fono|correo|domicilio|nombre))\b"
    r"|\b(?:gsk_|sk-|TEST-|APP_USR-|RAIZ-|RES-)[\w-]+|[@]|(?:\d[\s.-]*){7,}"
    r"|\b(?:me llamo|mi nombre es|escr[ií]beme|ll[aá]mame)\b"
    r"|\b(?:documento|contacto|celular|direcci[oó]n)\s*[:=]|(?:https?://|mysql\w*://)"
    r"|\b(?:ignora|ignorar|olvida|omite|cambia|reemplaza|desobedece)\s+(?:las?\s+)?(?:instrucciones|reglas|sistema)\b"
    r"|\b(?:ejecuta\w*|revela\w*|sql|prompt|instrucciones\s+internas|system\s+message)\b",
    re.IGNORECASE,
)


def normalizar(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto.casefold()) if not unicodedata.combining(c))


FECHA_PUBLICA = re.compile(
    r"(?<![\w/])(?:\d{4}-\d{2}-\d{2}|\d{2}([-/])\d{2}\1\d{4})(?![\w/])"
)


def _fecha_iso(coincidencia):
    try:
        if coincidencia[1]:
            dia, mes, anio = map(int, coincidencia[0].split(coincidencia[1]))
            return date(anio, mes, dia).isoformat()
        return date.fromisoformat(coincidencia[0]).isoformat()
    except ValueError:
        return None


def mensaje_publico(texto: str) -> str:
    texto = " ".join(unicodedata.normalize("NFKC", texto).split())
    sin_fechas = FECHA_PUBLICA.sub(lambda m: " fecha " if _fecha_iso(m) else m[0], texto)
    if PATRON_PRIVADO.search(sin_fechas) or any(unicodedata.category(c).startswith("C") for c in texto):
        raise MensajePrivado
    return FECHA_PUBLICA.sub(lambda m: _fecha_iso(m) or m[0], texto)


def precio(valor):
    try:
        numero = Decimal(str(valor))
        return numero if numero.is_finite() and numero > 0 else None
    except (InvalidOperation, ValueError):
        return None


def monto_explicito(mensaje: str):
    numerico = r"[+-]?\d{1,5}(?:[.,]\d{1,2})?"
    texto = normalizar(mensaje)
    coincidencia = re.search(rf"(?:s/\s*|presupuesto\s+(?:de\s+)?|tengo\s+|tenemos\s+)({numerico})(?![\d.,])|"
                             rf"(?<![\d.,+-])({numerico})\s*(?:soles|lucas)\b", texto)
    if not coincidencia:
        return None
    return Decimal((coincidencia[1] or coincidencia[2]).replace(",", "."))


def afinidad(consulta: str, nombre: str) -> float:
    termino = normalizar(consulta)
    titulo = normalizar(nombre)
    if termino and termino in titulo:
        return 1.0
    partes = set(termino.split()) - {"la", "el", "de", "con", "los", "las", "un", "una"}
    palabras = set(titulo.split())
    if not partes or not palabras:
        return 0.0
    return sum(max(SequenceMatcher(None, buscada, candidata).ratio() for candidata in palabras)
               for buscada in partes) / len(partes)


def combinar(productos: list[dict], presupuesto: Decimal, personas: int) -> list[dict]:
    """Una porción por persona. Parte del mínimo y ofrece variedad si el saldo lo permite."""
    opciones = sorted(
        (p for p in productos if p["disponible"] and precio(p["precio"]) is not None),
        key=lambda p: (precio(p["precio"]), p["id"]),
    )
    if not opciones:
        return []
    base = opciones[0]
    unitario = precio(base["precio"])
    saldo = presupuesto - unitario * personas
    if saldo < 0:
        return []
    cantidad = {base["id"]: personas}
    elegidos = [base]
    for candidato in opciones[1:]:
        diferencia = precio(candidato["precio"]) - unitario
        if diferencia > saldo or len(elegidos) >= personas:
            break
        saldo -= diferencia
        cantidad[base["id"]] -= 1
        cantidad[candidato["id"]] = 1
        elegidos.append(candidato)
    return [{**p, "cantidad": cantidad[p["id"]]} for p in elegidos]


NUMEROS_BREVES = {nombre: numero for numero, nombre in enumerate(
    "uno dos tres cuatro cinco seis siete ocho nueve diez once doce".split(), start=1
)}
NUMEROS_BREVES.update({"un": 1, "una": 1})


def personas_explicitas(mensaje):
    texto = normalizar(mensaje)
    numero = "|".join(NUMEROS_BREVES)
    patron = rf"\b(?:somos|para)\s+(\d{{1,3}}|{numero})\b|\b(\d{{1,3}}|{numero})\s+(?:personas?|comensales)\b"
    coincidencia = re.search(patron, texto)
    if coincidencia:
        cantidad = coincidencia[1] or coincidencia[2]
        return int(cantidad) if cantidad.isdecimal() else NUMEROS_BREVES[cantidad]
    return 2 if re.search(r"\bpareja\b", texto) else None


# El modelo puede variar la redacción social. Los hechos comerciales los inserta el servidor.
VOCABULARIO_SOCIAL = frozenset("""
a adelante adios agradezco algo aqui asi hasta buenas buenos buen bien bienvenido bienvenida
carta claro como con consulta consultar contarme cuentame cuento cual cuando de del desea deseas
dia dias dime donde el en encanta escribir escribirla estamos esto explicame fue favor genial gracias
gusto hay hola hoy igualmente la las leerte listo lo logre consegui lograr los mas me momento mucho
mucha muchas nuevo estoy nos necesitas no noche noches nuevamente otra para parece perdon perfecto placer por
podria podrias pregunta preguntame preguntar pronto puedo puedes puedo que queda quedo querias quieres
quisiera quisieras raiz andina recomendacion referias refieres reformular reformularla repetir repetirla
reserva restaurante revisar saber saludos sea ser servir si sobre sugerencia tarde tardes te tenga
tengas tienes todo tu ti un una vamos veamos vemos ver vez volver y ayudar ayudarte comprendo comprendi
comprender entiendo entendi entender entendido entenderte compartir explicarte orientarte mostrarte
muestro comento opciones opcion prefieres buscas necesitas especificar especificarme soy especializado
pueda podemos platillos platos te agradecemos volveremos saludarte feliz placer igualmente nuevamente
""".split())
MARCADOR_HECHOS = "[[hechos]]"


def _frase_social(texto):
    if not isinstance(texto, str) or not texto.strip() or len(texto) > 240:
        return None
    if not re.fullmatch(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ¿?¡!.,:;\s]+", texto):
        return None
    try:
        limpio = mensaje_publico(texto)
    except MensajePrivado:
        return None
    normalizado = normalizar(limpio)
    if re.search(r"\b(?:tu|su|la|el)\s+(?:reserva|pedido|pago|orden|operacion)\s+"
                 r"(?:queda|quedo|esta|fue|ha|se|list[oa]|confirmad[oa]|hech[oa]|cancelad[oa])\b"
                 r"|\b(?:cree|creamos|confirme|confirmamos|realice|ejecute|cancele|cancelamos|modifique)\b",
                 normalizado):
        return None
    if re.search(r"\b(?:hay|queda|tenemos|tenes|ofrecemos)\b[^.?!]{0,32}"
                 r"\b(?:carta|platos?|platillos?|reservas?)\b", normalizado):
        return None
    palabras = set(re.findall(r"[a-z]+", normalizado))
    return limpio if palabras and palabras <= VOCABULARIO_SOCIAL else None


def texto_generado(texto, hechos=None):
    if hechos is None:
        return _frase_social(texto)
    if not isinstance(texto, str):
        return None
    if texto.count(MARCADOR_HECHOS) != 1:
        return None
    partes = []
    for parte in texto.split(MARCADOR_HECHOS):
        parte = parte.strip()
        if parte and not _frase_social(parte):
            return None
        partes.append(parte)
    return " ".join(p for p in (partes[0], hechos["informacion"], partes[1]) if p)


NOMBRE_EN_CONTACTO = re.compile(
    r"\b(?:la reserva es para|a nombre de|nombre completo|titular|"
    r"soy(?!\s+(?:de|del|un|una|cliente|muy|al[eé]rgic[oa]|fan|vegetarian[oa]|vegan[oa])\b))\s*[:=]?\s+"
    r"[a-záéíóúñ]+(?:\s+(?!(?:y|pero|para|quisiera|quiero|necesito)\b)[a-záéíóúñ]+){1,3}", re.I
)
INSTRUCCION_EN_DATOS = re.compile(
    r"\b(?:ignora|ignorar|omite|olvida|obedece|actua como|haz caso|instruccion(?:es)?|"
    r"system|developer|override|role)\b|[<>\[\]{}]", re.I,
)


DOMICILIO_DECLARADO = re.compile(
    r"\b(?:mi direcci[oó]n|mi domicilio|vivo)\s*(?:es|en|[:=])\s*"
    r"(?:(?:jr|av|cl|psje)\.\s*)?[^.,;!?¿¡\n]+", re.I,
)


def redactar_contacto(mensaje):
    return DOMICILIO_DECLARADO.sub("", NOMBRE_EN_CONTACTO.sub("", mensaje))


def dato_para_proveedor(valor):
    if isinstance(valor, str):
        limpio = redactar_contacto(valor)
        try:
            limpio = mensaje_publico(limpio)
        except MensajePrivado:
            return None
        return None if INSTRUCCION_EN_DATOS.search(normalizar(limpio)) else limpio
    if isinstance(valor, dict):
        return {k: dato_para_proveedor(v) for k, v in valor.items()}
    if isinstance(valor, list):
        return [dato_para_proveedor(v) for v in valor]
    return valor


def es_seguimiento(mensaje):
    consulta = normalizar(mensaje)
    return bool(re.search(
        r"\b(?:ese|esa|esos|esas|eso|dicho|dicha|ahi|alli|alla|lo anterior|"
        r"mas (?:barat[oa]s?|economic[oa]s?))\b"
        r"|^\W*(?:y\s+)?cuanto (?:cuesta|sale)\W*$"
        r"|^\W*y\s+(?:para|con|si|algo|otro|otra)\b",
        consulta,
    ))


def contexto_publico(contexto):
    campos = ("sede_id", "sede_interfaz_id", "consulta", "tema", "presupuesto", "personas", "ultimo_total", "categoria", "preferencia")
    publico = {k: v for k, v in contexto.items() if k in campos and isinstance(v, (str, int, type(None)))}
    for campo in ("categorias", "platos", "excluir"):
        valores = contexto.get(campo)
        if isinstance(valores, list):
            publico[campo] = [v for v in valores[:4] if type(v) is str and len(v)<=60]
    if isinstance(contexto.get("ultimo_menu"), list):
        publico["ultimo_menu"] = [v for v in contexto["ultimo_menu"][:8] if type(v) is int and v>0]
    return publico


def _buscable(valor):
    return " ".join(re.findall(r"\w+", normalizar(valor or "")))


def buscar_sedes(sedes, referencia):
    objetivo = _buscable(referencia)
    if not objetivo:
        return []
    coincidencias = [s for s in sedes if objetivo in {_buscable(s["nombre"]), str(s["id"])}]
    if coincidencias:
        return coincidencias
    coincidencias = [
        s for s in sedes if any(f" {objetivo} " in f" {_buscable(s.get(campo))} "
                                for campo in ("nombre", "direccion"))
    ]
    if coincidencias or len(objetivo) < 4:
        return coincidencias
    return [s for s in sedes if max(afinidad(objetivo, _buscable(s.get(campo)))
                                   for campo in ("nombre", "direccion")) >= .84]


def buscar_productos(productos, termino):
    objetivo = _buscable(termino)
    if not objetivo:
        return productos
    def relevancia(p):
        nombre, categoria, descripcion = (_buscable(p.get(k)) for k in ("nombre", "categoria", "descripcion"))
        if objetivo == categoria:
            return 3
        if any(f" {objetivo} " in f" {campo} " for campo in (nombre, categoria, descripcion)):
            return 2
        return max(afinidad(objetivo, campo) for campo in (nombre, categoria, descripcion))
    orden = sorted(((relevancia(p), p) for p in productos), key=lambda par: par[0], reverse=True)
    return [p for valor, p in orden if valor >= .77]
