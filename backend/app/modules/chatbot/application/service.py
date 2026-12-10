"""Orquesta consultas públicas y compone respuestas con hechos verificados."""
from dataclasses import dataclass
from datetime import date, time
from decimal import Decimal
import re

from app.core.domain.tiempo import formatear_hora_12h

from ..domain.recomendaciones import combinar_opciones, en_categoria
from ..domain.reglas import (
    MensajePrivado, buscar_productos, buscar_sedes, contexto_publico, dato_para_proveedor, es_seguimiento, mensaje_publico,
    monto_explicito, normalizar, personas_explicitas, precio, redactar_contacto, texto_generado,
)
from .ports import CatalogoPublico, ConsultaPublicaInvalida, Interprete

OCASIONES_RESERVA = frozenset({"familiar", "romantica", "reunion"})

ACCESOS = {
    "carta": ("Ver carta", "/#carta"),
    "reservas": ("Ir a Reservas", "/reservas"),
    "takeaway": ("Ir a Takeaway", "/takeaway"),
}
INFO = {
    "reservas": "En Reservas puedes elegir sede, fecha, hora y número de personas. El formulario ofrece ocasiones familiar, romántica y reunión; puedes consultar o cancelar con tu código y acceso autorizado.",
    "takeaway": "En Takeaway puedes revisar la carta de tu sede y preparar un pedido para recoger.",
    "favoritos": "Los favoritos son personales. Entra a tu cuenta y usa «Mis favoritos» en la carta de la sede. El asistente solo consulta datos públicos.",
    "pagos": "Puedes pagar tus pedidos en línea con Yape o con tarjeta de crédito o débito.",
    "pedidos": "El sistema admite delivery y recojo cuando están habilitados en el flujo de pedido. Takeaway permite recoger en sede. Usa el código y el acceso autorizado del pedido para su seguimiento.",
}
HERRAMIENTAS = {
    "buscar_platos": ("Busca platos por nombre, descripción, precio o disponibilidad. Sin consulta muestra la carta.", {"consulta": "string", "categoria": "string"}),
    "consultar_carta": ("Muestra la carta de la sede seleccionada sin reutilizar una búsqueda anterior.", {}),
    "consultar_categorias": ("Lista categorías de la sede elegida.", {}),
    "recomendar_por_presupuesto": ("Elige combinaciones según soles y personas. Omite valores desconocidos.", {"presupuesto": "number", "personas": "integer"}),
    "consultar_sedes": ("Consulta sedes, ubicaciones y horarios públicos.", {}),
    "consultar_pagos": ("Consulta los métodos de pago en línea, incluidos Yape y tarjeta.", {}),
    "orientar": ("Orienta sobre los servicios. Tema válido: reservas, takeaway, pedidos, favoritos personales o pagos.", {"tema": "string"}),
    "aclarar": ("Solicita aclaración o redirige consultas fuera del restaurante, si hace falta.", {"motivo": "string"}),
}


HERRAMIENTAS.update({
    "disponibilidad_reserva": (
        "Consulta disponibilidad real de reservas. Fecha YYYY-MM-DD, hora opcional HH:MM, ocasión familiar, romantica o reunion y personas. No reserva.",
        {"fecha": "string", "hora": "string", "tipo_ocasion": "string", "num_personas": "integer"},
    ),
    "consultar_destacado": ("Consulta el plato recomendado de hoy que publicó la sede.", {}),
    "consultar_mas_vendido": (
        "Consulta el distintivo público de popularidad por ventas en los últimos 30 días de una sede. "
        "No equivale al favorito personal, la valoración ni el recomendado del día. "
        "Indica categoria si se pide una categoría; no hay desglose público por categoría o fecha.", {"categoria": "string"},
    ),
})
for nombre in ("buscar_platos", "consultar_carta", "consultar_categorias", "consultar_sedes",
               "recomendar_por_presupuesto", "disponibilidad_reserva", "consultar_destacado", "consultar_mas_vendido"):
    descripcion, tipos = HERRAMIENTAS[nombre]
    HERRAMIENTAS[nombre] = (
        descripcion + " Si se menciona otra sede, usa sede con su nombre o dirección; si no, omítela.",
        {**tipos, "sede": "string"},
    )
descripcion, tipos = HERRAMIENTAS["recomendar_por_presupuesto"]
HERRAMIENTAS["recomendar_por_presupuesto"] = (
    descripcion + " Interpreta preferencias como pollo, categorías reales solicitadas, productos expresos y exclusiones. "
    "Usa economico para pedir el menor precio, variar para otra sugerencia y agregar para sumar un componente.",
    {**tipos, "preferencia": "string", "categorias": "array", "platos": "array", "excluir": "array",
     "continuar": "boolean", "agregar": "boolean", "economico": "boolean", "variar": "boolean"},
)
HERRAMIENTAS["priorizar_recomendacion"] = (
    "Tras recibir opciones verificadas, elige por indice (1 a 3) la que mejor se ajusta al usuario sin cambiarla.",
    {"indice": "integer"},
)


def _parametros_validos(datos, tipos):
    clases = {"string": (str,), "number": (int, float), "integer": (int,), "boolean": (bool,), "array": (list,)}
    return all(
        k in tipos and type(v) in clases[tipos[k]]
        and (not isinstance(v, str) or len(v) <= 120)
        and (not isinstance(v, list) or len(v) <= 4 and all(type(t) is str and 0 < len(t.strip()) <= 60 for t in v))
        for k, v in datos.items()
    )


def respuesta(texto, productos=None, accesos=(), total=None):
    return {
        "mensaje": texto, "productos": productos or [],
        "accesos": [{"texto": ACCESOS[n][0], "ruta": ACCESOS[n][1]} for n in accesos],
        "total": str(total) if total is not None else None,
    }


def vista_plato(p):
    return {
        "id": p["id"], "nombre": p["nombre"],
        "descripcion": str(p.get("descripcion") or "")[:420],
        "precio": str(precio(p["precio"])),
        "disponible": p["disponible"], "imagen": p.get("imagen_url"), "categoria": p.get("categoria"),
        "valoracion_publica": p.get("valoracion_publica"),
    }


@dataclass(slots=True)
class Conversar:
    catalogo: CatalogoPublico
    interprete: Interprete

    def ejecutar(self, mensaje: str, sede_id: int | None, contexto: dict) -> tuple[dict, dict]:
        try:
            mensaje = mensaje_publico(redactar_contacto(mensaje))
        except MensajePrivado:
            return respuesta("Por seguridad, omite datos personales, claves y códigos. Puedo ayudarte con nuestra carta, sedes y servicios."), contexto
        if not mensaje or not any(c.isalpha() for c in mensaje):
            return respuesta("No entendí la consulta. Prueba preguntando por un plato, una sede o un presupuesto."), contexto
        contexto = contexto_publico(contexto)
        if contexto.get("sede_interfaz_id", contexto.get("sede_id")) != sede_id:
            contexto = {}
        seguimiento = es_seguimiento(mensaje)
        ajuste_menu = contexto.get("tema") == "recomendacion" and self._ajuste_recomendacion(mensaje)
        seguimiento = seguimiento or ajuste_menu
        consulta_previa = normalizar(mensaje)
        if contexto.get("categoria") and re.search(r"\b(?:esta|esa|aquella) categoria\b", consulta_previa):
            seguimiento = True
        base = {"sede_id": sede_id, "sede_interfaz_id": sede_id}
        datos_vigentes = {**base, **contexto} if seguimiento else base
        accion, datos = self.interprete.decidir(mensaje, dato_para_proveedor(datos_vigentes))
        if accion == "recomendar_por_presupuesto" and isinstance(datos,dict) and datos.get("continuar") is False:
            datos_vigentes = base
            seguimiento = False
        if accion is None:
            texto = texto_generado(datos.get("texto")) if isinstance(datos, dict) else None
            resultado = respuesta(texto or "¿Podrías contarme un poco más sobre lo que buscas?")
            return resultado, {**base, **contexto}

        mas_barato = seguimiento and bool(re.search(r"\bmas (barat[oa]s?|economic[oa]s?)\b", normalizar(mensaje)))
        resultados = []
        consultadas = []
        siguiente = datos_vigentes
        redactado = None
        for _ in range(2):
            definicion = HERRAMIENTAS.get(accion) if isinstance(accion, str) else None
            if (not definicion or not isinstance(datos, dict) or not _parametros_validos(datos, definicion[1])
                    or (accion, datos) in consultadas):
                break
            consultadas.append((accion, datos))
            if accion == "priorizar_recomendacion":
                if not resultados or not resultados[-1].get("alternativas") or "indice" not in datos:
                    break
                resultado = resultados[-1]
                opciones = resultado["alternativas"]
                if not 1 <= datos["indice"] <= len(opciones):
                    break
                opciones.insert(0, opciones.pop(datos["indice"] - 1))
                resultado.update(productos=opciones[0]["productos"], total=opciones[0]["total"])
                redactado = self.interprete.redactar(dato_para_proveedor(self._hechos(resultado)))
                break
            resultado, siguiente = self._consultar(
                accion, datos, mensaje, siguiente.get("sede_id", sede_id), siguiente, mas_barato,
            )
            hechos = self._hechos(resultado)
            resultados.append(resultado)
            redactado = self.interprete.redactar(dato_para_proveedor(hechos))
            if not isinstance(redactado, tuple):
                break
            accion, datos = redactado
            redactado = None

        if not resultados:
            return respuesta("¿Puedes reformular tu consulta sobre Raíz Andina?"), contexto
        resultado = resultados[-1]
        recomendada = next((r for r in reversed(resultados) if r.get("alternativas")), None)
        if recomendada:
            resultado = recomendada
            principal = resultado["alternativas"][0]
            siguiente = {**siguiente, "ultimo_total":principal["total"],
                         "ultimo_menu":[p["id"] for p in principal["productos"]]}
        elif len(resultados) == 2:
            con_total = next((r for r in reversed(resultados) if r["total"] is not None), None)
            agrupadas = [con_total] if con_total is not None else resultados
            tarjetas = {p["id"]: p for r in agrupadas for p in r["productos"]}
            enlaces = {a["ruta"]: a for r in resultados for a in r["accesos"]}
            resultado.update(
                mensaje="\n".join(dict.fromkeys(r["mensaje"] for r in resultados)),
                productos=list(tarjetas.values())[:6], accesos=list(enlaces.values()),
                total=next((r["total"] for r in reversed(resultados) if r["total"] is not None), None),
            )
        resultado["mensaje"] = texto_generado(redactado, {"informacion": resultado["mensaje"]}) or resultado["mensaje"]
        return resultado, {**contexto_publico(siguiente), "sede_interfaz_id": sede_id}

    @staticmethod
    def _hechos(resultado):
        hechos = {
            "informacion": resultado["mensaje"],
            "platos": [{
                "nombre": p["nombre"], "precio": p["precio"], "disponible": p["disponible"], "categoria": p.get("categoria"),
                "descripcion": p["descripcion"][:120], **({"cantidad": p["cantidad"]} if "cantidad" in p else {}),
                **({"valoracion_publica": p["valoracion_publica"]} if p.get("valoracion_publica") is not None else {}),
            } for p in resultado["productos"][:6]],
            "total": resultado["total"],
        }
        if resultado.get("alternativas"):
            hechos["opciones_verificadas"] = [
                {"indice":i,"productos":[p["nombre"][:80] for p in opcion["productos"]],
                 "total":opcion["total"],"restante":opcion["restante"]}
                for i,opcion in enumerate(resultado["alternativas"],1)
            ]
        if indicador := resultado.pop("indicador_ventas", None):
            hechos["indicador_ventas"] = indicador
        if indice := resultado.pop("indice_catalogo", None):
            hechos["indice_catalogo"] = indice
        return hechos

    def _consultar(self, accion, datos, mensaje, sede_id, contexto, mas_barato):
        if accion == "aclarar":
            if datos.get("motivo") == "fuera":
                return respuesta("Soy el asistente de Raíz Andina. Puedo orientarte sobre nuestra carta, sedes, reservas y Takeaway."), contexto
            return respuesta("¿Podrías reformular tu consulta? Puedes decir un plato, cuántas personas son o tu presupuesto."), contexto
        if accion in ("consultar_pagos", "orientar"):
            tema = "pagos" if accion == "consultar_pagos" else datos.get("tema")
            if isinstance(tema, str):
                tema = normalizar(tema.strip())
                if tema in {"yape", "tarjeta", "pago", "medios de pago", "metodos de pago"}:
                    tema = "pagos"
            if tema == "favoritos personales":
                tema = "favoritos"
            if not isinstance(tema, str) or tema not in INFO:
                return respuesta("¿Quieres consultar sobre reservas, Takeaway o pagos?"), contexto
            return respuesta(INFO[tema], accesos=(tema,) if tema in ACCESOS else ()), {**contexto, "tema": tema}
        sedes = self.catalogo.sedes()
        referencia = datos.get("sede")
        if referencia:
            candidatas = buscar_sedes(sedes, referencia)
            if len(candidatas) != 1:
                opciones = candidatas or sedes
                texto = "La referencia coincide con más de una sede." if candidatas else "No encontré una sede con esa referencia."
                return respuesta(texto + " Sedes: " + ", ".join(s["nombre"] for s in opciones[:8])), contexto
            sede_id = candidatas[0]["id"]
            contexto = {**contexto, "sede_id": sede_id}
        sede = next((s for s in sedes if s["id"] == sede_id), None)
        if sede_id is not None and sede is None:
            return respuesta("Selecciona una sede activa para consultar su carta."), {}
        if accion == "consultar_sedes":
            seleccion = [sede] if sede else sedes
            lineas = [f"{s['nombre']} · {s.get('direccion') or 'Dirección sin registrar'} · "
                      f"{s.get('hora_apertura') or 'sin horario'} a {s.get('hora_cierre') or 'sin horario'}"
                      for s in seleccion[:8]]
            return respuesta("\n".join(lineas) or "No hay sedes activas para mostrar."), contexto
        if sede is None:
            return respuesta("Elige una sede para ver sus precios y disponibilidad.", accesos=("carta",)), contexto
        if accion == "disponibilidad_reserva":
            return self._reserva(datos, sede), contexto
        if accion == "consultar_mas_vendido":
            categoria = datos.get("categoria") or contexto.get("categoria")
            ganador = self.catalogo.mas_vendido(sede_id)
            if categoria:
                visible = ganador is not None and bool(en_categoria([ganador], categoria))
                texto = f"La carta de {sede['nombre']} no publica un ranking de ventas por categoría."
                if visible:
                    texto += f" {ganador['nombre']} tiene el distintivo «Más vendido» de la sede en los últimos 30 días."
                return respuesta(texto, [vista_plato(ganador)] if visible else [], ("carta",)), contexto
            periodo = "últimos 30 días"
            tarjetas = [vista_plato(ganador)] if ganador else []
            texto = (
                f"{ganador['nombre']} tiene el distintivo «Más vendido» en {sede['nombre']} durante los {periodo}."
                if ganador else f"La carta de {sede['nombre']} no muestra un distintivo «Más vendido» para los {periodo}."
            )
            resultado = respuesta(texto, tarjetas, ("carta",))
            resultado["indicador_ventas"] = {"periodo_dias": 30, "producto": ganador["nombre"] if ganador else None}
            return resultado, contexto
        if accion == "consultar_destacado":
            destacado = self.catalogo.destacado(sede_id)
            plato = destacado.get("platillo")
            if not plato or not precio(plato.get("precio")):
                return respuesta("Esta sede no ha publicado un plato recomendado para hoy.", accesos=("carta",)), contexto
            tarjeta = vista_plato({**plato, "imagen_url": plato.get("imagen_url")})
            return respuesta("Este es el plato recomendado publicado para hoy.", [tarjeta], ("carta",)), contexto
        if accion == "consultar_categorias":
            nombres = [p["nombre"] for p in self.catalogo.categorias(sede_id)]
            return respuesta("Categorías de " + sede["nombre"] + ": " + ", ".join(nombres) if nombres
                             else "Esta sede aún no tiene categorías públicas.", accesos=("carta",)), contexto
        catalogo = [p for p in self.catalogo.productos(sede_id) if precio(p.get("precio")) is not None]
        platos = list(map(vista_plato, catalogo))
        if accion == "recomendar_por_presupuesto":
            return self._recomendar(platos, datos, mensaje, contexto, mas_barato)
        categoria = datos.get("categoria") or contexto.get("categoria")
        if accion == "buscar_platos" and categoria:
            platos = en_categoria(platos, categoria)
        if accion == "consultar_carta":
            contexto = {k:v for k,v in contexto.items() if k!="categoria"}
        termino = "" if accion == "consultar_carta" else datos.get("consulta", contexto.get("consulta", ""))
        if not isinstance(termino, str) or len(termino) > 100:
            return respuesta("Indícame el nombre del plato que buscas."), contexto
        if termino:
            platos = buscar_productos(platos, termino.strip())
        nuevo = {**contexto, "sede_id": sede_id}
        if accion == "buscar_platos" and categoria and dato_para_proveedor(categoria):
            nuevo["categoria"] = categoria
        if platos:
            nuevo["consulta"] = platos[0]["nombre"] if termino else ""
        if termino and len(platos) == 1:
            plato = platos[0]
            estado = "disponible" if plato["disponible"] else "agotado"
            texto = f"{plato['nombre']} cuesta S/ {precio(plato['precio']):.2f} en {sede['nombre']} y figura como {estado}."
            texto += " Para confirmar ingredientes o alérgenos, consulta con la sede."
        elif platos:
            texto = f"Encontré estos productos en {sede['nombre']}. Para confirmar ingredientes o alérgenos, consulta con la sede."
        else:
            texto = "No encontré productos publicados que coincidan con la búsqueda en esta sede."
        resultado = respuesta(texto, platos[:6], ("carta",))
        if accion == "consultar_carta":
            resultado["indice_catalogo"] = [
                {"nombre": p["nombre"][:80], "categoria": (p["categoria"] or "")[:45],
                 "precio": p["precio"], "disponible": p["disponible"]} for p in platos[:36]
            ]
        return resultado, nuevo


    @staticmethod
    def _ajuste_recomendacion(mensaje):
        texto = normalizar(mensaje).strip("¿?¡!. ")
        if re.search(r"\b(?:reserva|pedido|horarios?|yape|tarjeta|ubicacion|sede|takeaway|como|cuanto|solo|unicamente)\b", texto):
            return False
        return bool(re.match(r"^(?:(?:y )?(?:agrega|anade|incluye|quita|elimina|sin|no quiero|prefiero|mejor)\b"
                             r"|quiero (?!saber\b|ver\b|consultar\b)|(?:(?:recomiendame|sugiereme) )?(?:algo|otra opcion) (?:diferente|distint[oa]))", texto))

    def _recomendar(self, platos, datos, mensaje, contexto, mas_barato):
        presupuesto = monto_explicito(mensaje)
        if presupuesto is not None and presupuesto <= 0:
            return respuesta("Indícame un presupuesto mayor a cero para buscar opciones."), contexto
        previo = precio(contexto.get("presupuesto"))
        interpretado = precio(datos.get("presupuesto"))
        if not mas_barato and presupuesto is None and interpretado is not None and interpretado != previo:
            return respuesta("Indícame el presupuesto en cifras y en soles para respetarlo con precisión."), contexto
        presupuesto = presupuesto or previo
        personas = personas_explicitas(mensaje)
        if personas is None:
            personas = contexto.get("personas", 1) if mas_barato else datos.get("personas", contexto.get("personas", 1))
        if (presupuesto is not None and presupuesto > 10000) or type(personas) is not int or not 1 <= personas <= 30:
            return respuesta("Indícame un presupuesto en soles y cuántas personas son (hasta 30)."), contexto

        def perfil(campo):
            nuevo = datos.get(campo)
            anterior = contexto.get(campo, [])
            if nuevo is None:
                return anterior
            valores = [t for t in dato_para_proveedor(nuevo) if t]
            if datos.get("agregar") or (campo=="excluir" and valores):
                valores = list(dict.fromkeys([*anterior,*valores]))
            return valores[-4:]

        categorias, excluir, productos = (perfil(c) for c in ("categorias","excluir","platos"))
        texto_usuario = normalizar(mensaje)
        agregar = datos.get("agregar") or bool(re.match(r"^\W*(?:agrega|incluye|anade)\b", texto_usuario))
        if agregar:
            categorias = list(dict.fromkeys([*contexto.get("categorias", []),*categorias]))[-4:]
            if not contexto.get("categorias"):
                anteriores = [p for p in platos if p["id"] in contexto.get("ultimo_menu", [])]
                preferida = contexto.get("preferencia", "")
                base = (buscar_productos(anteriores, preferida) if preferida else []) or en_categoria(anteriores, "principal") or anteriores
                if base and base[0].get("categoria"):
                    categorias = list(dict.fromkeys([base[0]["categoria"], *categorias]))[-4:]
        if "excluir" in datos and "categorias" not in datos:
            excluidas = {p["id"] for c in excluir for p in en_categoria(platos,c)}
            categorias = [c for c in categorias if not en_categoria(platos,c)
                          or any(p["id"] not in excluidas for p in en_categoria(platos,c))]
        if not categorias and contexto.get("categoria") and re.search(r"\b(?:esta|esa|aquella) categoria\b", texto_usuario):
            categorias = [contexto["categoria"]]
        preferencia = dato_para_proveedor(datos.get("preferencia", contexto.get("preferencia",""))) or ""
        nuevo = {**contexto,"personas":personas,"tema":"recomendacion","categorias":categorias,
                 "excluir":excluir,"platos":productos,"preferencia":preferencia}
        if len(categorias)==1:
            nuevo["categoria"] = categorias[0]
        if presupuesto is not None:
            nuevo["presupuesto"] = str(presupuesto)

        tope = presupuesto
        ultimo = precio(contexto.get("ultimo_total"))
        if mas_barato and ultimo is not None:
            inferior = ultimo - Decimal("0.01")
            tope = min(tope, inferior) if tope is not None else inferior
        variar = datos.get("variar") or bool(re.search(r"\b(?:diferente|distint[oa]|otra opcion)\b",texto_usuario))
        economico = datos.get("economico", False)
        solo = bool(re.search(r"\b(?:solo|unicamente|exclusivamente)\b", texto_usuario))
        combinar_preferencia = (agregar or bool(datos.get("preferencia"))) and not solo
        alternativas = combinar_opciones(
            platos, tope, personas, categorias=categorias, excluir=excluir, productos=productos,
            preferencia=preferencia, economico=economico, variar=contexto.get("ultimo_menu",[]) if variar else (),
            sumar_preferencia=combinar_preferencia,
        )
        aviso = ""
        if not alternativas and productos and not mas_barato:
            relacionadas = list(dict.fromkeys(
                p["categoria"] for termino in productos for p in buscar_productos(platos, termino) if p.get("categoria")
            ))
            if categorias or relacionadas:
                alternativas = combinar_opciones(
                    platos, tope, personas, categorias=categorias or relacionadas, excluir=excluir,
                    preferencia=preferencia, economico=economico, sumar_preferencia=combinar_preferencia,
                )
                if alternativas:
                    aviso = "No encontré una combinación con los productos solicitados. Estas opciones son de las categorías relacionadas. "
        if not alternativas and tope is not None and not (categorias or productos or preferencia or mas_barato):
            economicos = [p for p in platos if precio(p["precio"])*personas <= tope]
            alternativas = combinar_opciones(economicos, tope, personas, excluir=excluir, permitir_extras=False)
            if alternativas:
                aviso = "El presupuesto no alcanza para un plato principal por persona. Estas son opciones disponibles. "
        if not alternativas and personas > 1 and tope is not None and not mas_barato:
            alternativas = combinar_opciones(
                platos, tope, 1, categorias=categorias, excluir=excluir, productos=productos,
                preferencia=preferencia, economico=economico, sumar_preferencia=combinar_preferencia,
            )
            if alternativas:
                aviso = f"No encontré una opción para {personas} personas con ese presupuesto. "
                personas = 1
        if not alternativas:
            texto = ("No encontré una opción más económica con esos criterios." if mas_barato else
                     "No encontré una combinación disponible que cumpla todos esos criterios. "
                     "Puedes cambiar una categoría o ajustar la cantidad y revisar la carta.")
            return respuesta(texto, accesos=("carta",)), nuevo

        for alternativa in alternativas:
            alternativa["restante"] = (f"{presupuesto-Decimal(alternativa['total']):.2f}"
                                       if presupuesto is not None else None)
        publico = "una persona" if personas==1 else f"{personas} personas"
        if economico:
            texto = f"Esta es la opción disponible más económica para {publico} según tu consulta."
        else:
            texto = (f"Te propongo opciones por separado para {publico}." if len(alternativas)>1
                     else f"Encontré esta opción para {publico}.")
        resultado = respuesta(aviso+texto, alternativas[0]["productos"], ("carta",), alternativas[0]["total"])
        resultado["alternativas"] = alternativas
        return resultado, nuevo


    def _reserva(self, datos, sede):
        try:
            fecha = date.fromisoformat(datos.get("fecha", ""))
            hora = time.fromisoformat(datos["hora"]) if datos.get("hora") else None
            personas = datos.get("num_personas")
            ocasion = datos.get("tipo_ocasion")
            if ocasion not in OCASIONES_RESERVA or type(personas) is not int or not 1 <= personas <= 30:
                raise ValueError
        except (ValueError, TypeError):
            return respuesta("Para consultar mesas necesito fecha, número de personas y tipo de ocasión. La hora es opcional.",
                             accesos=("reservas",))
        parametros = {"fecha": fecha.isoformat(), "tipo_ocasion": ocasion, "num_personas": personas}
        if hora is not None:
            parametros["hora"] = hora.strftime("%H:%M")
        try:
            disponibilidad = self.catalogo.disponibilidad(sede["id"], parametros)
        except ConsultaPublicaInvalida:
            return respuesta("El servicio de reservas no admite esos parámetros. Puedes verificar la fecha en Reservas.",
                             accesos=("reservas",))
        texto = f"{sede['nombre']} · {fecha:%d/%m/%Y} · {personas} personas. "
        if hora is not None:
            texto += formatear_hora_12h(hora) + ". "
        texto += "Se encontró disponibilidad." if disponibilidad["disponible"] else "No se encontró disponibilidad."
        sugeridos = disponibilidad.get("horarios_sugeridos", [])
        if sugeridos:
            texto += " Horarios disponibles: " + ", ".join(formatear_hora_12h(time.fromisoformat(h)) for h in sugeridos)
        return respuesta(texto, accesos=("reservas",))
