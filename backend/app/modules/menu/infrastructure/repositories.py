"""Repositorio SQLAlchemy y operaciones persistentes del módulo Menú."""
from collections.abc import Callable
from typing import Any

from sqlalchemy import func, or_

from app.models.categoria import Categoria
from app.models.producto import Producto
from app.models.producto_etiqueta import ProductoEtiqueta
from app.modules.menu.domain.categorias import CATEGORIAS_INICIALES, NOMBRE_MAX, NOMBRE_MIN, normalizar_nombre, orden_valido
from app.modules.menu.application.mas_vendidos import DestacadosMasVendidos, sin_mas_vendido_manual
from app.utils.decorators import verificar_sede
from app.utils.exceptions import ServiceError

from .carta_cache import RedisCartaCache

SEDE_ID_DEFECTO = 1


class SqlAlchemyOperacionesMenu:
    """Implementa los puertos de Menú usando la sesión ORM actual.

    La clase queda confinada a infraestructura: los casos de uso y las rutas
    no conocen ni los modelos SQLAlchemy ni Redis/Cloudinary.
    """

    def __init__(
        self,
        session: Any,
        cache: RedisCartaCache,
        almacenamiento_imagenes: Any,
        registrar_auditoria: Callable[..., None],
        mas_vendidos: DestacadosMasVendidos | None = None,
    ) -> None:
        self._session = session
        self._cache = cache
        self._almacenamiento_imagenes = almacenamiento_imagenes
        self._registrar_auditoria = registrar_auditoria
        self._mas_vendidos = mas_vendidos

    def _aplicar_mas_vendido(self, sede_id: int | None, productos: list[dict]) -> list[dict]:
        if sede_id is None:
            for producto in productos:
                producto["etiquetas"] = sin_mas_vendido_manual(producto.get("etiquetas"))
            return productos
        if self._mas_vendidos is None:
            return productos
        return self._mas_vendidos.aplicar(sede_id, productos)

    def consultar_carta_publica_sede(self, sede_id: int) -> list[dict]:
        # Categorías de la sede (las globales heredadas, si siguen activas, también; tras la migración están ocultas).
        categorias = (
            Categoria.query.filter(Categoria.activo.is_(True), or_(Categoria.sede_id == sede_id, Categoria.sede_id.is_(None)))
            .order_by(Categoria.orden, Categoria.id)
            .all()
        )
        carta = [categoria.to_dict(include_platillos=True, solo_activos=True, sede_id=sede_id) for categoria in categorias]
        self._aplicar_mas_vendido(sede_id, [producto for categoria in carta for producto in categoria["platillos"]])
        return carta

    def listar_categorias_publicas(self, sede_id: int | None, consulta_publica=None) -> list[dict]:
        if sede_id is None:
            categorias = Categoria.query.filter_by(activo=True).order_by(Categoria.orden, Categoria.id).all()
            return [categoria.to_dict(include_platillos=True, solo_activos=True) for categoria in categorias]
        return self._cache.obtener_o_cargar(sede_id, consulta_publica or self.consultar_carta_publica_sede)

    # ------------------------------------------------------------------ categorías configurables por sede
    def listar_categorias_admin(self, sede_id: int | None = None) -> list[dict]:
        """Categorías de la sede, ocultas incluidas, con su cantidad de productos (para el panel)."""
        query = Categoria.query
        if sede_id is not None:
            query = query.filter_by(sede_id=sede_id)
        categorias = query.order_by(Categoria.orden, Categoria.id).all()
        conteo = dict(
            self._session.query(Producto.categoria_id, func.count(Producto.id))
            .filter(Producto.categoria_id.in_([c.id for c in categorias] or [0]))
            .group_by(Producto.categoria_id)
            .all()
        )
        return [{**c.to_dict(), "total_productos": int(conteo.get(c.id, 0))} for c in categorias]

    def _categoria_de_la_sede(self, categoria_id: int, sede_alcance: int | None) -> Categoria:
        """404 uniforme: una categoría ajena (de otra sede) es indistinguible de una inexistente."""
        categoria = self._session.get(Categoria, categoria_id)
        if categoria is None or (sede_alcance is not None and categoria.sede_id != sede_alcance):
            raise ServiceError("Categoría no encontrada.", 404, codigo="CATEGORIA_NO_ENCONTRADA")
        return categoria

    def _nombre_en_uso(self, sede_id: int | None, nombre: str, excluir_id: int | None = None) -> bool:
        consulta = Categoria.query.filter(Categoria.sede_id == sede_id, func.lower(Categoria.nombre) == nombre.lower())
        if excluir_id is not None:
            consulta = consulta.filter(Categoria.id != excluir_id)
        return consulta.first() is not None

    def crear_categoria(self, datos: dict, actor_id: int | None = None) -> dict:
        sede_id = datos["sede_id"]
        nombre = normalizar_nombre(datos["nombre"])
        if not NOMBRE_MIN <= len(nombre) <= NOMBRE_MAX:
            raise ServiceError("El nombre debe tener entre 2 y 100 caracteres.", 422, campo="nombre", codigo="NOMBRE_INVALIDO")
        if self._nombre_en_uso(sede_id, nombre):
            raise ServiceError("Ya existe una categoría con ese nombre en esta sede.", 409, campo="nombre", codigo="CATEGORIA_DUPLICADA")
        siguiente = (self._session.query(func.max(Categoria.orden)).filter_by(sede_id=sede_id).scalar() or 0) + 1
        categoria = Categoria(sede_id=sede_id, nombre=nombre, descripcion=datos.get("descripcion"), orden=siguiente, activo=True)
        self._session.add(categoria)
        self._session.commit()
        self.invalidar_cache_carta_sede(sede_id)
        self._registrar_auditoria(actor_id, sede_id, "CREAR", "categorias", categoria.id, datos_antes=None, datos_despues=categoria.to_dict())
        return categoria.to_dict()

    def actualizar_categoria(self, categoria_id: int, datos: dict, sede_alcance: int | None = None, actor_id: int | None = None) -> dict:
        categoria = self._categoria_de_la_sede(categoria_id, sede_alcance)
        antes = categoria.to_dict()
        if "nombre" in datos:
            nombre = normalizar_nombre(datos["nombre"])
            if not NOMBRE_MIN <= len(nombre) <= NOMBRE_MAX:
                raise ServiceError("El nombre debe tener entre 2 y 100 caracteres.", 422, campo="nombre", codigo="NOMBRE_INVALIDO")
            if nombre != categoria.nombre and self._nombre_en_uso(categoria.sede_id, nombre, categoria.id):
                raise ServiceError("Ya existe una categoría con ese nombre en esta sede.", 409, campo="nombre", codigo="CATEGORIA_DUPLICADA")
            categoria.nombre = nombre
        if "descripcion" in datos:
            categoria.descripcion = datos["descripcion"]
        if "activo" in datos:
            categoria.activo = bool(datos["activo"])
        self._session.commit()
        self.invalidar_cache_carta_sede(categoria.sede_id) if categoria.sede_id else self.invalidar_cache_carta_todas_las_sedes()
        self._registrar_auditoria(actor_id, categoria.sede_id, "EDITAR", "categorias", categoria.id, datos_antes=antes, datos_despues=categoria.to_dict())
        return categoria.to_dict()

    def ordenar_categorias(self, sede_id: int, ids: list[int], actor_id: int | None = None) -> list[dict]:
        categorias = Categoria.query.filter_by(sede_id=sede_id).all()
        if not orden_valido(ids, [c.id for c in categorias]):
            raise ServiceError("El orden debe incluir todas las categorías de la sede, una sola vez.", 422, campo="ids", codigo="ORDEN_INVALIDO")
        por_id = {c.id: c for c in categorias}
        cambios = []
        for posicion, categoria_id in enumerate(ids, start=1):
            categoria = por_id[categoria_id]
            if categoria.orden != posicion:
                cambios.append((categoria, categoria.to_dict()))
                categoria.orden = posicion
        self._session.commit()
        if cambios:
            self.invalidar_cache_carta_sede(sede_id)
        for categoria, antes in cambios:
            self._registrar_auditoria(actor_id, sede_id, "EDITAR", "categorias", categoria.id, datos_antes=antes, datos_despues=categoria.to_dict())
        return self.listar_categorias_admin(sede_id)

    def eliminar_categoria(self, categoria_id: int, sede_alcance: int | None = None, actor_id: int | None = None, mover_a: int | None = None) -> dict:
        categoria = self._categoria_de_la_sede(categoria_id, sede_alcance)
        productos = Producto.query.filter_by(categoria_id=categoria.id).all()
        destino = None
        if mover_a is not None:
            if mover_a == categoria.id:
                raise ServiceError("Elige otra categoría para mover los productos.", 422, campo="mover_a", codigo="DESTINO_INVALIDO")
            destino = self._categoria_de_la_sede(mover_a, categoria.sede_id)  # solo de la misma sede; si no, 404 uniforme
        if productos and destino is None:
            raise ServiceError(
                f"La categoría tiene {len(productos)} producto(s). Muévelos a otra categoría para poder eliminarla.",
                409, codigo="CATEGORIA_CON_PRODUCTOS", detalles=[{"total_productos": len(productos)}],
            )
        antes = categoria.to_dict()
        for producto in productos:
            producto.categoria_id = destino.id
        self._session.flush()
        self._session.delete(categoria)
        self._session.commit()
        self.invalidar_cache_carta_sede(categoria.sede_id) if categoria.sede_id else self.invalidar_cache_carta_todas_las_sedes()
        if productos:
            antes = {**antes, "productos_movidos": len(productos), "movidos_a": destino.id}
        self._registrar_auditoria(actor_id, categoria.sede_id, "ELIMINAR", "categorias", categoria_id, datos_antes=antes, datos_despues=None)
        return {"eliminada": categoria_id, "productos_movidos": len(productos), "movidos_a": destino.id if destino else None}

    def sembrar_categorias_iniciales(self, sede_id: int) -> int:
        """Crea las categorías iniciales que falten en una sede (idempotente). Devuelve cuántas creó."""
        existentes = {c.nombre.lower() for c in Categoria.query.filter_by(sede_id=sede_id).all()}
        creadas = 0
        for orden, nombre in enumerate(CATEGORIAS_INICIALES, start=1):
            if nombre.lower() not in existentes:
                self._session.add(Categoria(sede_id=sede_id, nombre=nombre, orden=orden, activo=True))
                creadas += 1
        self._session.commit()
        if creadas:
            self.invalidar_cache_carta_sede(sede_id)
        return creadas

    def _exigir_categoria_de_la_sede(self, categoria_id: int, sede_id: int) -> None:
        """Un producto solo usa categorías de su sede (o las globales heredadas): 404 uniforme si no."""
        categoria = self._session.get(Categoria, categoria_id)
        if categoria is None or categoria.sede_id not in (None, sede_id):
            raise ServiceError("Categoría no encontrada.", 404, campo="categoria_id", codigo="CATEGORIA_NO_ENCONTRADA")

    def listar_platillos(self, categoria_id: int | None = None, activo: bool | None = None, sede_id: int | None = None) -> list[dict]:
        query = Producto.query
        if sede_id is not None:
            query = query.filter_by(sede_id=sede_id)
        if categoria_id is not None:
            query = query.filter_by(categoria_id=categoria_id)
        if activo is not None:
            query = query.filter_by(activo=activo)
        productos = query.order_by(Producto.nombre).all()
        etiquetas = ProductoEtiqueta.mapa([p.id for p in productos])
        respuesta = [{**p.to_dict(), "etiquetas": etiquetas.get(p.id, [])} for p in productos]
        return self._aplicar_mas_vendido(sede_id, respuesta)

    def crear_platillo(self, datos: dict, sede_id: int | None = None, actor_id: int | None = None) -> dict:
        sede_final = sede_id if sede_id is not None else datos.get("sede_id", SEDE_ID_DEFECTO)
        self._exigir_categoria_de_la_sede(datos["categoria_id"], sede_final)
        if Producto.query.filter_by(sede_id=sede_final, nombre=datos["nombre"]).first():
            raise ServiceError("Ya existe un producto con ese nombre en esta sede.", 409, campo="nombre")
        platillo = Producto(sede_id=sede_final, nombre=datos["nombre"], descripcion=datos.get("descripcion"), precio=datos["precio"], imagen_url=datos.get("imagen_url"), categoria_id=datos["categoria_id"], activo=True)
        self._session.add(platillo)
        self._session.commit()
        self.invalidar_cache_carta_sede(platillo.sede_id)
        self._registrar_auditoria(actor_id, platillo.sede_id, "CREAR", "productos", platillo.id, datos_antes=None, datos_despues=platillo.to_dict())
        return platillo.to_dict()

    def actualizar_platillo(self, platillo_id: int, datos: dict, sede_id: int | None = None, actor_id: int | None = None) -> dict:
        platillo = self._obtener_platillo_autorizado(platillo_id, sede_id)
        antes = platillo.to_dict()
        if "categoria_id" in datos:
            self._exigir_categoria_de_la_sede(datos["categoria_id"], platillo.sede_id)
            platillo.categoria_id = datos["categoria_id"]
        if "nombre" in datos and datos["nombre"] != platillo.nombre:
            if Producto.query.filter_by(sede_id=platillo.sede_id, nombre=datos["nombre"]).first():
                raise ServiceError("Ya existe un producto con ese nombre en esta sede.", 409, campo="nombre")
            platillo.nombre = datos["nombre"]
        for campo in ("descripcion", "precio", "imagen_url"):
            if campo in datos:
                setattr(platillo, campo, datos[campo])
        self._session.commit()
        self.invalidar_cache_carta_sede(platillo.sede_id)
        self._registrar_auditoria(actor_id, platillo.sede_id, "EDITAR", "productos", platillo.id, datos_antes=antes, datos_despues=platillo.to_dict())
        return platillo.to_dict()

    def cambiar_visibilidad_platillo(self, platillo_id: int, activo: bool, sede_id: int | None = None, actor_id: int | None = None) -> None:
        platillo = self._obtener_platillo_autorizado(platillo_id, sede_id)
        antes = platillo.to_dict()
        platillo.activo = activo
        self._session.commit()
        self.invalidar_cache_carta_sede(platillo.sede_id)
        self._registrar_auditoria(actor_id, platillo.sede_id, "EDITAR", "productos", platillo.id, datos_antes=antes, datos_despues=platillo.to_dict())

    def marcar_agotado_manual(self, platillo_id: int, agotado: bool, sede_id: int | None = None, actor_id: int | None = None) -> dict:
        platillo = self._obtener_platillo_autorizado(platillo_id, sede_id)
        antes = platillo.to_dict()
        platillo.agotado_manual = agotado
        self._session.commit()
        self.invalidar_cache_carta_sede(platillo.sede_id)
        self._registrar_auditoria(actor_id, platillo.sede_id, "EDITAR", "productos", platillo.id, datos_antes=antes, datos_despues=platillo.to_dict())
        return platillo.to_dict()

    def establecer_agotado_automatico(self, producto_id: int, agotado: bool, confirmar: bool = True) -> dict:
        """Puerto que empleará Inventario sin conocer los modelos de Menú."""
        platillo = self._obtener_platillo_autorizado(producto_id, None)
        platillo.agotado_auto = agotado
        if confirmar:
            self._session.commit()
        else:
            self._session.flush()
        self.invalidar_cache_carta_sede(platillo.sede_id)
        return platillo.to_dict()

    def subir_imagen_platillo(self, platillo_id: int, archivo: Any, sede_id: int | None = None, actor_id: int | None = None) -> dict:
        platillo = self._obtener_platillo_autorizado(platillo_id, sede_id)
        imagen_url, public_id = self._almacenamiento_imagenes.subir_imagen(archivo)
        public_id_anterior = platillo.imagen_public_id
        antes = platillo.to_dict()
        platillo.imagen_url = imagen_url
        platillo.imagen_public_id = public_id
        self._session.commit()
        self.invalidar_cache_carta_sede(platillo.sede_id)
        self._registrar_auditoria(actor_id, platillo.sede_id, "EDITAR", "productos", platillo.id, datos_antes=antes, datos_despues=platillo.to_dict())
        if public_id_anterior:
            self._almacenamiento_imagenes.eliminar_imagen(public_id_anterior)
        return platillo.to_dict()

    def invalidar_cache_carta_sede(self, sede_id: int) -> None:
        self._cache.invalidar_sede(sede_id)

    def invalidar_cache_carta_todas_las_sedes(self) -> None:
        self._cache.invalidar_todas_las_sedes()

    def metricas_cache_carta(self) -> dict:
        return self._cache.metricas()

    def _obtener_platillo_autorizado(self, platillo_id: int, sede_id: int | None):
        platillo = self._session.get(Producto, platillo_id)
        if not platillo:
            raise ServiceError("Platillo no encontrado.", 404)
        verificar_sede(sede_id, platillo.sede_id)
        return platillo
