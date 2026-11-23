"""Persistencia SQLAlchemy de sedes y parámetros."""
from datetime import datetime

from app.models.auditoria import Auditoria
from app.models.parametro import Parametro
from sqlalchemy import select

from app.models.sede import Sede
from app.models.sede_portada import SedePortada
from app.core.domain.tiempo import ahora_columna


class RepositorioSedesSqlAlchemy:
    """Implementa los puertos de Sedes sin exponer modelos a la aplicación."""

    def __init__(self, session) -> None:
        self._session = session

    def listar_activas(self) -> list[dict]:
        sedes = Sede.query.filter_by(activa=True).order_by(Sede.nombre).all()
        return [sede.to_dict() for sede in sedes]

    def listar_todas(self) -> list[dict]:
        return [sede.to_dict() for sede in Sede.query.order_by(Sede.nombre).all()]

    def existe_nombre(self, nombre: str, excluir_id: int | None = None) -> bool:
        consulta = Sede.query.filter_by(nombre=nombre)
        if excluir_id is not None:
            consulta = consulta.filter(Sede.id != excluir_id)
        return consulta.first() is not None

    def crear_sede(self, datos: dict) -> dict:
        sede = Sede(
            nombre=datos["nombre"],
            direccion=datos["direccion"],
            telefono=datos.get("telefono"),
            hora_apertura=datos["hora_apertura"],
            hora_cierre=datos["hora_cierre"],
            activa=True,
        )
        self._session.add(sede)
        self._session.commit()
        return sede.to_dict()

    def obtener_sede(self, sede_id: int) -> dict | None:
        sede = self._session.get(Sede, sede_id)
        return sede.to_dict() if sede else None

    def actualizar_sede(self, sede_id: int, datos: dict) -> tuple[dict, dict]:
        sede = self._session.get(Sede, sede_id)
        if sede is None:
            raise RuntimeError("La sede fue eliminada durante la actualización.")
        antes = sede.to_dict()
        for campo in ("nombre", "direccion", "telefono", "hora_apertura", "hora_cierre"):
            if campo in datos:
                setattr(sede, campo, datos[campo])
        self._session.commit()
        return antes, sede.to_dict()

    def cambiar_estado_sede(self, sede_id: int, activa: bool) -> tuple[dict, dict] | None:
        sede = self._session.get(Sede, sede_id)
        if sede is None:
            return None
        antes = sede.to_dict()
        sede.activa = activa
        self._session.commit()
        return antes, sede.to_dict()

    def listar_portadas(self, sede_id: int):
        sede = self._session.get(Sede, sede_id)
        return None if sede is None else [p.to_dict() for p in sede.portadas]

    def agregar_portada(self, sede_id: int, url: str, public_id: str | None, maximo: int):
        sede = self._session.execute(select(Sede).where(Sede.id == sede_id).with_for_update()).scalar_one_or_none()
        if sede is None or len(sede.portadas) >= maximo:  # con la fila de la sede bloqueada: dos subidas simultáneas no pasan el tope
            return None
        antes = sede.to_dict()
        sede.portadas.append(SedePortada(url=url, public_id=public_id, orden=len(sede.portadas) + 1))
        self._session.commit()
        return antes, sede.to_dict()

    def quitar_portada(self, sede_id: int, portada_id: int):
        sede = self._session.get(Sede, sede_id)
        foto = next((p for p in sede.portadas if p.id == portada_id), None) if sede else None
        if foto is None:
            return None
        antes, public_id = sede.to_dict(), foto.public_id
        sede.portadas.remove(foto)
        for orden, restante in enumerate(sede.portadas, start=1):
            restante.orden = orden
        self._session.commit()
        return antes, sede.to_dict(), public_id

    def ordenar_portadas(self, sede_id: int, ids: list[int]):
        sede = self._session.get(Sede, sede_id)
        if sede is None or sorted(ids) != sorted(p.id for p in sede.portadas):
            return None
        antes = sede.to_dict()
        por_id = {p.id: p for p in sede.portadas}
        for orden, portada_id in enumerate(ids, start=1):
            por_id[portada_id].orden = orden
        self._session.commit()
        self._session.refresh(sede)
        return antes, sede.to_dict()

    def obtener_configuracion(self, sede_id: int | None) -> dict:
        efectiva = Parametro.get_all_dict(sede_id=None)
        if sede_id is not None:
            efectiva.update(Parametro.get_all_dict(sede_id=sede_id))
        return efectiva

    def guardar_configuracion(self, items: list[dict[str, str]], sede_id: int | None) -> None:
        for item in items:
            parametro = Parametro.query.filter_by(
                clave=item["clave"], sede_id=sede_id
            ).first()
            if parametro is None:
                self._session.add(
                    Parametro(clave=item["clave"], valor=item["valor"], sede_id=sede_id)
                )
            else:
                parametro.valor = item["valor"]
        self._session.commit()

    def listar_parametros(self) -> list[dict]:
        parametros = Parametro.query.order_by(Parametro.clave, Parametro.sede_id).all()
        return [parametro.to_dict() for parametro in parametros]

    def obtener_parametro(self, parametro_id: int) -> dict | None:
        parametro = self._session.get(Parametro, parametro_id)
        return parametro.to_dict() if parametro else None

    def ultimas_modificaciones(self) -> dict:
        """Última edición de cada parámetro, tomada de la auditoría (la tabla no guarda quién ni cuándo).

        Devuelve `{parametro_id: {"en": datetime, "por": nombre}}` y la clave "fidelizacion" con la última edición de los
        niveles (esa pestaña guarda los cinco valores en una sola operación).
        """
        resultado: dict = {}
        filas = (
            Auditoria.query.filter(Auditoria.accion == "EDITAR", Auditoria.entidad.in_(("parametros", "fidelizacion_niveles")))
            .order_by(Auditoria.id.desc())
            .all()
        )
        for fila in filas:
            clave = "fidelizacion" if fila.entidad == "fidelizacion_niveles" else fila.entidad_id
            if clave not in resultado:
                resultado[clave] = {"en": fila.created_at, "por": fila.usuario.nombre if fila.usuario else None}
        return resultado

    def actualizar_parametro(
        self, parametro_id: int, valor: str
    ) -> tuple[dict, dict] | None:
        parametro = self._session.get(Parametro, parametro_id)
        if parametro is None:
            return None
        antes = parametro.to_dict()
        parametro.valor = valor
        parametro.updated_at = ahora_columna()
        self._session.commit()
        return antes, parametro.to_dict()
