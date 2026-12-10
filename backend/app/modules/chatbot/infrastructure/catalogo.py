"""Proyecta exclusivamente datos publicados por los servicios de Menú y Sedes."""
from datetime import date, time
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener
from urllib.parse import urlsplit

from app.core.domain.tiempo import formatear_hora_12h
from app.modules.menu.application.mas_vendidos import ETIQUETA_MAS_VENDIDO
from app.modules.menu.bootstrap import crear_gestion_destacados, crear_servicio_menu
from app.modules.reservas.bootstrap import crear_servicio_reservas
from app.modules.reservas.domain.reglas import ErrorReglaReserva
from app.modules.sedes.bootstrap import crear_servicio_sedes

from ..application.ports import ConsultaPublicaInvalida, FuentePublicaNoDisponible


def _imagen_publica(url):
    if not isinstance(url, str):
        return None
    try:
        partes = urlsplit(url)
        if partes.scheme == "https" and partes.netloc == "res.cloudinary.com":
            return url
    except ValueError:
        pass
    return None


def _horario(valor):
    return formatear_hora_12h(time.fromisoformat(valor)) if valor else None


def _sede_publica(s):
    return {"id": s["id"], "nombre": s["nombre"], "direccion": s.get("direccion"),
            "hora_apertura": _horario(s.get("hora_apertura")), "hora_cierre": _horario(s.get("hora_cierre"))}


def _producto_publico(p, categoria=None):
    return {
        "id": p["id"], "nombre": p["nombre"], "descripcion": p.get("descripcion"), "precio": p["precio"],
        "categoria": categoria or p.get("categoria"), "disponible": p["disponible"],
        "imagen_url": _imagen_publica(p.get("imagen_url")),
        "valoracion_publica": p.get("calificacion_promedio") if p.get("calificacion_total") else None,
    }


class CatalogoDesdeServicios:
    def sedes(self):
        return [_sede_publica(s) for s in crear_servicio_sedes().listar_sedes_activas()]

    def categorias(self, sede_id):
        return crear_servicio_menu().listar_categorias_publicas(sede_id)

    def productos(self, sede_id):
        return [_producto_publico(p, c["nombre"]) for c in self.categorias(sede_id) for p in c["platillos"]]

    def mas_vendido(self, sede_id):
        return next((
            _producto_publico(p, c["nombre"])
            for c in self.categorias(sede_id) for p in c["platillos"]
            if ETIQUETA_MAS_VENDIDO in (p.get("etiquetas") or ())
        ), None)

    def disponibilidad(self, sede_id, parametros):
        try:
            return crear_servicio_reservas().consultar_disponibilidad(
                sede_id, date.fromisoformat(parametros["fecha"]), parametros["tipo_ocasion"],
                parametros["num_personas"], time.fromisoformat(parametros["hora"]) if parametros.get("hora") else None,
            )
        except ErrorReglaReserva as error:
            if error.status_code >= 500:
                raise FuentePublicaNoDisponible("reservas/disponibilidad") from None
            raise ConsultaPublicaInvalida from None

    def destacado(self, sede_id):
        return crear_gestion_destacados().recomendado_de_hoy(sede_id)


class _SinRedirecciones(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class CatalogoPublicoLoopback(CatalogoDesdeServicios):
    """Vista aislada: solo contratos públicos GET en el backend local habitual."""

    _RUTAS = {
        "sedes": (set(), list),
        "categorias": ({"sede_id"}, list),
        "platillos": ({"activo", "sede_id"}, list),
        "reservas/disponibilidad": ({"sede_id", "fecha", "hora", "tipo_ocasion", "num_personas"}, dict),
        "recomendado-del-dia": ({"sede_id"}, dict),
    }

    def __init__(self):
        self._http = build_opener(ProxyHandler({}), _SinRedirecciones())

    def consultar(self, nombre, parametros=None):
        claves, tipo = self._RUTAS[nombre]
        params = parametros or {}
        query = urlencode({k: v for k, v in params.items() if k in claves and v is not None})
        url = "http://127.0.0.1:5000/api/" + nombre + ("?" + query if query else "")
        try:
            with self._http.open(url, timeout=2.5) as respuesta:
                cuerpo = respuesta.read(1_048_577)
                if len(cuerpo) > 1_048_576:
                    raise ValueError
                datos = json.loads(cuerpo)
                if not isinstance(datos, tipo):
                    raise ValueError
                return datos
        except HTTPError as error:
            if nombre == "reservas/disponibilidad" and error.code in {400, 404, 409, 422}:
                raise ConsultaPublicaInvalida from None
            raise FuentePublicaNoDisponible(nombre) from None
        except (URLError, OSError, ValueError):
            raise FuentePublicaNoDisponible(nombre) from None

    def sedes(self):
        return [_sede_publica(s) for s in self.consultar("sedes")]

    def categorias(self, sede_id):
        return self.consultar("categorias", {"sede_id": sede_id})

    def disponibilidad(self, sede_id, parametros):
        return self.consultar("reservas/disponibilidad", {**parametros, "sede_id": sede_id})

    def destacado(self, sede_id):
        return self.consultar("recomendado-del-dia", {"sede_id": sede_id})
