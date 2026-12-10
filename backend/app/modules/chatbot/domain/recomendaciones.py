"""Construye opciones comprobables a partir de la carta pública de una sede."""
from collections import Counter
from decimal import Decimal
import re

from .reglas import buscar_productos, combinar, normalizar, precio


def _clave(texto):
    return " ".join(re.findall(r"[a-z0-9]+", normalizar(texto or "")))


def _contiene(texto, termino):
    return bool(termino and f" {termino} " in f" {texto} ")


def _rol(texto):
    """Interpreta etiquetas culinarias abiertas sin exigir nombres de categoría fijos."""
    roles = (
        ("bebida", r"bebidas?|refrescos?|jugos?|infusiones?|coctel(?:es)?|gaseosas?|drink(?:s)?"),
        ("postre", r"postres?|dulces?|helados?|reposteria"),
        ("entrada", r"entradas?|aperitivos?|piqueos?|entremeses?"),
        ("principal", r"principales?|principal|fondos?|tipic[oa]s?|parrillas?|pescados?|carnes?|pollos?"),
    )
    return next((rol for rol, patron in roles if re.search(rf"\b(?:{patron})\b", texto)), None)


def en_categoria(platos, categoria):
    termino = _clave(categoria)
    exactos = [p for p in platos if _clave(p.get("categoria")) == termino]
    if exactos:
        return exactos
    parciales = [p for p in platos if _contiene(_clave(p.get("categoria")), termino)]
    if parciales:
        return parciales
    rol = _rol(termino)
    if rol and not re.search(r"\b(?:tipic[oa]s?|parrillas?|pescados?|carnes?|pollos?)\b", termino):
        return [p for p in platos if _rol(_clave(p.get("categoria"))) == rol]
    return []


def _coinciden(platos, texto):
    termino = _clave(texto)
    if not termino:
        return []
    directos = [p for p in platos if any(_contiene(_clave(p.get(campo)), termino)
                                        for campo in ("nombre", "descripcion", "categoria"))]
    return directos or buscar_productos(platos, texto)


def combinar_opciones(platos, presupuesto, personas, *, categorias=(), excluir=(), productos=(),
                       preferencia="", economico=False, variar=(), permitir_extras=True, sumar_preferencia=False):
    """Prueba toda la carta y acota los candidatos intermedios entre componentes."""
    disponibles = [p for p in platos if p["disponible"] and precio(p["precio"]) is not None]
    ids_excluidos = {
        p["id"] for termino in excluir
        for p in (en_categoria(disponibles, termino) or _coinciden(disponibles, termino))
    }
    disponibles = [p for p in disponibles if p["id"] not in ids_excluidos]
    if not disponibles:
        return []

    por_id = {p["id"]:p for p in disponibles}
    costes = {i:precio(p["precio"]) for i,p in por_id.items()}
    roles = {i:_rol(_clave(p.get("categoria"))) or _rol(_clave(p["nombre"])) for i,p in por_id.items()}
    grupos = []
    for termino in productos:
        coincidencias = _coinciden(disponibles, termino)
        if not coincidencias:
            return []
        grupos.append(coincidencias)
    for categoria in categorias:
        opciones = en_categoria(disponibles, categoria)
        if not opciones:
            return []
        ids_categoria = {p["id"] for p in opciones}
        ids_grupos = [{p["id"] for p in grupo} for grupo in grupos]
        if any(ids <= ids_categoria for ids in ids_grupos):
            continue
        solapada = next((j for j, ids in enumerate(ids_grupos) if j >= len(productos) and ids_categoria < ids), None)
        if solapada is not None:
            grupos[solapada] = opciones
        else:
            grupos.append(opciones)

    preferidos = {p["id"] for p in _coinciden(disponibles, preferencia)} if preferencia else set()
    if preferencia and not preferidos:
        return []
    if grupos and preferidos:
        candidatos = [j for j,g in enumerate(grupos) if any(p["id"] in preferidos for p in g)]
        if candidatos:
            j = next((j for j in candidatos if any(roles[p["id"]] == "principal" for p in grupos[j])), candidatos[0])
            grupos[j] = [p for p in grupos[j] if p["id"] in preferidos]
        elif sumar_preferencia:
            grupos.insert(0, [por_id[i] for i in sorted(preferidos)])
        else:
            return []
    if len(grupos) > 6:
        return []

    if not grupos:
        candidatos = [p for p in disponibles if not preferidos or p["id"] in preferidos]
        principales = [p for p in candidatos if roles[p["id"]] in ("principal",None)]
        grupos.append(principales or candidatos)
    requeridos = len(grupos)
    opcionales = []
    if permitir_extras and not economico and not (categorias or productos) and presupuesto is not None:
        for rol in ("entrada","bebida","postre"):
            alternativas = [p for p in disponibles if roles[p["id"]]==rol]
            if alternativas:
                opcionales.append(alternativas)

    # Cada componente aporta una porción por persona. Para un grupo también se
    # prueba una variante repartida con la porción más económica de su categoría.
    def porciones(grupo):
        ids = sorted({p["id"] for p in grupo},key=lambda i:(costes[i],i))
        base = ids[0]
        if personas > 2:
            tope = presupuesto if presupuesto is not None else costes[ids[-1]]*personas
            repartido = combinar(grupo, tope, personas)
            if repartido:
                yield tuple(sorted((p["id"],p["cantidad"]) for p in repartido)), sum(
                    costes[p["id"]]*p["cantidad"] for p in repartido
                )
        for i in ids:
            yield ((i,personas),), costes[i]*personas
            if personas>1 and i!=base:
                yield tuple(sorted(((i,1),(base,personas-1)))), costes[i]+costes[base]*(personas-1)

    def juntar(previo, nuevo):
        cantidades = Counter(dict(previo))
        cantidades.update(dict(nuevo))
        return tuple(sorted(cantidades.items()))

    def coste_valido(valor):
        return presupuesto is None or valor<=presupuesto

    estados = {((),0):Decimal(0)}
    for j,grupo in enumerate(grupos+opcionales):
        opciones = list(porciones(grupo))
        siguientes = dict(estados) if j>=requeridos else {}
        for (lineas,cursos),importe in estados.items():
            for adicionales,coste in opciones:
                if j>=requeridos and any(roles[i]==roles[adicionales[0][0]] for i,_ in lineas):
                    continue
                total = importe+coste
                if coste_valido(total):
                    siguientes[juntar(lineas,adicionales),cursos+1] = total
        if not siguientes:
            return []
        # Por cantidad de componentes se retienen opciones económicas y variadas.
        estados = {}
        for cursos in sorted({c for _,c in siguientes}):
            segmento = [(k,v) for k,v in siguientes.items() if k[1]==cursos]
            baratos = sorted(segmento,key=lambda par:(par[1],par[0]))
            variados = sorted(segmento,key=lambda par:(-len(par[0][0]),par[1],par[0]))
            espaciados = baratos[::max(1,len(baratos)//10)][:10]
            estados.update(baratos[:8]+variados[:8]+espaciados)

    # Un postre o bebida por sí solo puede ser válido cuando se pide esa
    # categoría o cuando el presupuesto no permite un plato de fondo.
    if not estados:
        return []
    candidatos = [(lineas,cursos,total) for (lineas,cursos),total in estados.items()]
    previa = frozenset(variar)
    distintos = [c for c in candidatos if frozenset(i for i,_ in c[0])!=previa]
    if previa and distintos:
        candidatos = distintos
    alternativa_economica = min(candidatos,key=lambda c:(c[2],-len(c[0]),c[0]))
    totales = sorted(c[2] for c in candidatos)
    referencia = presupuesto*Decimal("0.75") if presupuesto is not None else totales[len(totales)//2]
    orden = sorted(candidatos,key=lambda c:(-c[1],-len(c[0]),abs(c[2]-referencia),c[2],c[0]))
    seleccion = [alternativa_economica] if economico else [orden[0],alternativa_economica,*orden[1:]]
    alternativas = []
    vistas = set()
    for lineas,_,total in seleccion:
        if lineas in vistas:
            continue
        vistas.add(lineas)
        productos_opcion = [{**por_id[i],"cantidad":n,"subtotal":f"{costes[i]*n:.2f}"} for i,n in lineas]
        alternativas.append({
            "productos":productos_opcion, "personas":personas, "total":f"{total:.2f}",
            "restante":f"{presupuesto-total:.2f}" if presupuesto is not None else None,
        })
        if len(alternativas)==3:
            break
    return alternativas
