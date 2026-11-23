"""Casos de uso de Sedes independientes de Flask y SQLAlchemy."""
import logging

from app.modules.sedes.domain.catalogo_parametros import (
    CATALOGO,
    definicion_de,
    mensaje_valor_invalido,
    validar_valor_numerico,
)
from app.modules.sedes.domain.configuracion import (
    ErrorReglaSedes,
    normalizar_items_configuracion,
    normalizar_valor_parametro,
)

from .ports import AlmacenamientoImagenes, AuditoriaSedes, RepositorioSedes

logger = logging.getLogger(__name__)
CARPETA_PORTADAS = "raiz-andina/portadas"
MAXIMO_PORTADAS = 5


class ServicioSedes:
    def __init__(
        self,
        repositorio: RepositorioSedes,
        auditoria: AuditoriaSedes,
        almacenamiento: AlmacenamientoImagenes | None = None,
        sembrar_categorias=None,
    ) -> None:
        self._repositorio = repositorio
        self._auditoria = auditoria
        self._almacenamiento = almacenamiento
        self._sembrar_categorias = sembrar_categorias  # puerto hacia Menú: categorías iniciales de la sede nueva

    def listar_sedes_activas(self) -> list[dict]:
        return self._repositorio.listar_activas()

    def listar_sedes_admin(self) -> list[dict]:
        return self._repositorio.listar_todas()

    def crear_sede(self, datos: dict, actor_id: int | None = None) -> dict:
        if self._repositorio.existe_nombre(datos["nombre"]):
            raise ErrorReglaSedes("Ya existe una sede con ese nombre.", 409, campo="nombre")
        sede = self._repositorio.crear_sede(datos)
        if self._sembrar_categorias is not None:
            self._sembrar_categorias(sede["id"])
        self._auditoria(actor_id, sede["id"], "CREAR", "sedes", sede["id"], datos_antes=None, datos_despues=sede)
        return sede

    def actualizar_sede(self, sede_id: int, datos: dict, actor_id: int | None = None) -> dict:
        sede = self._repositorio.obtener_sede(sede_id)
        if sede is None:
            raise ErrorReglaSedes("Sede no encontrada.", 404)
        if "nombre" in datos and datos["nombre"] != sede["nombre"] and self._repositorio.existe_nombre(datos["nombre"], sede_id):
            raise ErrorReglaSedes("Ya existe una sede con ese nombre.", 409, campo="nombre")
        antes, despues = self._repositorio.actualizar_sede(sede_id, datos)
        self._auditoria(actor_id, sede_id, "EDITAR", "sedes", sede_id, datos_antes=antes, datos_despues=despues)
        return despues

    def cambiar_estado_sede(self, sede_id: int, activa: bool, actor_id: int | None = None) -> dict:
        resultado = self._repositorio.cambiar_estado_sede(sede_id, activa)
        if resultado is None:
            raise ErrorReglaSedes("Sede no encontrada.", 404)
        antes, despues = resultado
        self._auditoria(actor_id, sede_id, "EDITAR", "sedes", sede_id, datos_antes=antes, datos_despues=despues)
        return despues

    # ------------------------------------------------------------------ galería de portadas (máximo 5 fotos)
    def listar_portadas(self, sede_id: int, sede_alcance: int | None) -> list[dict]:
        self._exigir_alcance(sede_id, sede_alcance)
        fotos = self._repositorio.listar_portadas(sede_id)
        if fotos is None:
            raise ErrorReglaSedes("Sede no encontrada.", 404)
        return fotos

    def subir_portada(self, sede_id: int, archivo, sede_alcance: int | None, actor_id: int | None = None) -> list[dict]:
        """Agrega una foto al final de la galería. Solo el ADMIN_SEDE de la sede (alcance del JWT) o el SUPER_ADMIN."""
        fotos = self.listar_portadas(sede_id, sede_alcance)
        if len(fotos) >= MAXIMO_PORTADAS:
            raise self._limite()
        url, public_id = self._almacenamiento.subir_imagen(archivo, CARPETA_PORTADAS)  # valida tipo y tamaño
        resultado = self._repositorio.agregar_portada(sede_id, url, public_id, MAXIMO_PORTADAS)
        if resultado is None:  # carrera: otra subida llenó la galería entre la comprobación y el guardado
            self._borrar_en_nube(public_id)
            raise self._limite()
        antes, despues = resultado
        self._auditoria(actor_id, sede_id, "EDITAR", "sedes", sede_id, datos_antes=antes, datos_despues=despues)
        return despues["portadas"]

    def quitar_portada(self, sede_id: int, portada_id: int, sede_alcance: int | None, actor_id: int | None = None) -> list[dict]:
        self.listar_portadas(sede_id, sede_alcance)
        resultado = self._repositorio.quitar_portada(sede_id, portada_id)
        if resultado is None:
            raise ErrorReglaSedes("Foto no encontrada.", 404)
        antes, despues, public_id = resultado
        self._auditoria(actor_id, sede_id, "EDITAR", "sedes", sede_id, datos_antes=antes, datos_despues=despues)
        self._borrar_en_nube(public_id)
        return despues["portadas"]

    def ordenar_portadas(self, sede_id: int, ids: list[int], sede_alcance: int | None, actor_id: int | None = None) -> list[dict]:
        self.listar_portadas(sede_id, sede_alcance)
        resultado = self._repositorio.ordenar_portadas(sede_id, ids)
        if resultado is None:
            raise ErrorReglaSedes("El orden debe incluir todas las fotos de la galería, una sola vez.", 422, campo="ids")
        antes, despues = resultado
        if antes["portadas"] != despues["portadas"]:
            self._auditoria(actor_id, sede_id, "EDITAR", "sedes", sede_id, datos_antes=antes, datos_despues=despues)
        return despues["portadas"]

    @staticmethod
    def _limite() -> ErrorReglaSedes:
        return ErrorReglaSedes(f"La galería admite como máximo {MAXIMO_PORTADAS} fotos. Quita una para subir otra.", 409)

    def _exigir_alcance(self, sede_id: int, sede_alcance: int | None) -> None:
        # 404 uniforme: un administrador no averigua si existe una sede ajena.
        if sede_alcance is not None and sede_alcance != sede_id:
            raise ErrorReglaSedes("Sede no encontrada.", 404)

    def _borrar_en_nube(self, public_id: str | None) -> None:
        if not public_id:
            return
        try:
            self._almacenamiento.eliminar_imagen(public_id)  # tras el commit
        except Exception:  # noqa: BLE001 - el cambio ya quedó guardado; la imagen solo queda huérfana
            logger.warning("No se pudo borrar una foto de portada en el almacén de imágenes.")

    def obtener_configuracion(self, sede_id: int | None = None) -> dict:
        return self._repositorio.obtener_configuracion(sede_id)

    def actualizar_configuracion(self, datos, sede_id: int | None = None) -> None:
        self._repositorio.guardar_configuracion(
            normalizar_items_configuracion(datos), sede_id
        )

    def listar_parametros(self) -> list[dict]:
        """Parámetros con sus metadatos (grupo, nombre, descripción, unidad, límites, defecto) y su última modificación."""
        modificaciones = self._repositorio.ultimas_modificaciones()
        return [self._enriquecer(fila, modificaciones) for fila in self._repositorio.listar_parametros()]

    @staticmethod
    def _enriquecer(fila: dict, modificaciones: dict) -> dict:
        definicion = definicion_de(fila["clave"], fila.get("descripcion"))
        conocida = fila["clave"] in CATALOGO
        ultima = modificaciones.get("fidelizacion" if definicion.solo_lectura else fila["id"])
        if ultima is None and definicion.solo_lectura:
            ultima = modificaciones.get(fila["id"])
        return {
            **fila,
            "grupo": definicion.grupo,
            "nombre": definicion.nombre,
            "descripcion": definicion.descripcion,
            "referencia": (fila.get("descripcion") or "") if conocida else "",
            "unidad": definicion.unidad,
            "tipo": definicion.tipo,
            "minimo": definicion.minimo,
            "maximo": definicion.maximo,
            "valor_defecto": definicion.defecto,
            "solo_lectura": definicion.solo_lectura,
            "modificado_en": ultima["en"].isoformat() if ultima else None,
            "modificado_por": ultima["por"] if ultima else None,
        }

    def actualizar_parametro(self, parametro_id: int, valor, actor_id: int | None = None) -> dict:
        texto = normalizar_valor_parametro(valor)
        actual = self._repositorio.obtener_parametro(parametro_id)
        if actual is None:
            raise ErrorReglaSedes("Parámetro no encontrado.", 404)
        definicion = definicion_de(actual["clave"])
        if definicion.solo_lectura:
            raise ErrorReglaSedes(
                "Los parámetros de Fidelización se administran en la pestaña Fidelización.", 409, campo="valor"
            )
        if definicion.tipo != "texto":
            normalizado = validar_valor_numerico(definicion, texto)
            if normalizado is None:
                raise ErrorReglaSedes(mensaje_valor_invalido(definicion), 422, campo="valor")
            texto = normalizado
        resultado = self._repositorio.actualizar_parametro(parametro_id, texto)
        antes, despues = resultado
        self._auditoria(actor_id, despues.get("sede_id"), "EDITAR", "parametros", parametro_id, datos_antes=antes, datos_despues=despues)
        return despues
