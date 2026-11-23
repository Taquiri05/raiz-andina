"""Persistencia SQLAlchemy de la lista de espera."""
from contextlib import contextmanager
from datetime import date, time

from sqlalchemy import and_, or_, select

from app.models.lista_espera import ListaEspera
from app.models.parametro import Parametro
from app.models.sede import Sede
from app.models.usuario import Usuario

from app.modules.lista_espera.domain.reglas import ESPERANDO, ESTADOS_ACTIVOS, NOTIFICADO


def _a_dict(fila: ListaEspera) -> dict:
    return {
        "id": fila.id,
        "sede_id": fila.sede_id,
        "usuario_id": fila.usuario_id,
        "cliente_nombre": fila.cliente_nombre,
        "cliente_contacto": fila.cliente_contacto,
        "token_hash": fila.token_hash,
        "fecha": fila.fecha,
        "hora": fila.hora,
        "num_personas": fila.num_personas,
        "tipo_ocasion": fila.tipo_ocasion,
        "estado": fila.estado,
        "notificado_at": fila.notificado_at,
        "created_at": fila.created_at,
    }


class RepositorioListaEsperaSqlAlchemy:
    def __init__(self, session) -> None:
        self._session = session

    @contextmanager
    def transaccion(self):
        # Cierra la lectura implícita que dejara una consulta previa: la transacción nueva
        # empieza limpia y su primera instrucción es el bloqueo de la sede.
        if self._session().in_transaction():
            self._session.commit()
        with self._session.begin():
            yield

    def obtener_sede(self, sede_id: int, *, bloquear: bool = False) -> dict | None:
        consulta = select(Sede).where(Sede.id == sede_id)
        if bloquear:
            consulta = consulta.with_for_update()
        sede = self._session.execute(consulta).scalar_one_or_none()
        return None if sede is None else {"id": sede.id, "activa": bool(sede.activa)}

    def obtener_parametro(self, clave: str, defecto: str) -> str:
        return Parametro.get_valor(clave, defecto)

    def obtener_perfil(self, usuario_id: int) -> dict | None:
        usuario = self._session.get(Usuario, usuario_id)
        if usuario is None:
            return None
        return {"nombre": usuario.nombre, "telefono": getattr(usuario, "telefono", None)}

    def crear(self, datos: dict) -> dict:
        fila = ListaEspera(estado=ESPERANDO, **datos)
        self._session.add(fila)
        self._session.flush()
        return _a_dict(fila)

    def obtener(self, entrada_id: int, *, bloquear: bool = False) -> dict | None:
        consulta = select(ListaEspera).where(ListaEspera.id == entrada_id)
        if bloquear:
            consulta = consulta.with_for_update()
        fila = self._session.execute(consulta).scalar_one_or_none()
        return None if fila is None else _a_dict(fila)

    def listar_activas_de_usuario(self, usuario_id: int) -> list[dict]:
        consulta = (
            select(ListaEspera)
            .where(ListaEspera.usuario_id == usuario_id, ListaEspera.estado.in_(ESTADOS_ACTIVOS))
            .order_by(ListaEspera.fecha, ListaEspera.hora, ListaEspera.id)
        )
        return [_a_dict(f) for f in self._session.execute(consulta).scalars()]

    def listar(self, sede_id: int, fecha: date, estado: str, *, bloquear: bool = False) -> list[dict]:
        consulta = (
            select(ListaEspera)
            .where(ListaEspera.sede_id == sede_id, ListaEspera.fecha == fecha, ListaEspera.estado == estado)
            .order_by(ListaEspera.created_at, ListaEspera.id)
        )
        if bloquear:
            consulta = consulta.with_for_update()
        return [_a_dict(f) for f in self._session.execute(consulta).scalars()]

    def listar_notificadas_de_identidad(
        self, sede_id: int, fecha: date, usuario_id: int | None, contacto: str | None
    ) -> list[dict]:
        if usuario_id is not None:
            identidad = ListaEspera.usuario_id == usuario_id
        else:
            identidad = and_(ListaEspera.usuario_id.is_(None), ListaEspera.cliente_contacto == contacto)
        consulta = (
            select(ListaEspera)
            .where(
                ListaEspera.sede_id == sede_id,
                ListaEspera.fecha == fecha,
                ListaEspera.estado == NOTIFICADO,
                identidad,
            )
            .order_by(ListaEspera.id)
            .with_for_update()
        )
        return [_a_dict(f) for f in self._session.execute(consulta).scalars()]

    def _de_identidad(self, usuario_id: int | None, contacto: str | None):
        if usuario_id is not None:
            return ListaEspera.usuario_id == usuario_id
        return and_(ListaEspera.usuario_id.is_(None), ListaEspera.cliente_contacto == contacto)

    def contar_activas(self, usuario_id: int | None, contacto: str | None) -> int:
        consulta = select(ListaEspera.id).where(
            self._de_identidad(usuario_id, contacto), ListaEspera.estado.in_(ESTADOS_ACTIVOS)
        )
        return len(self._session.execute(consulta).all())

    def existe_duplicada(
        self, usuario_id: int | None, contacto: str | None, sede_id: int, fecha: date, hora: time
    ) -> bool:
        consulta = select(ListaEspera.id).where(
            self._de_identidad(usuario_id, contacto),
            ListaEspera.sede_id == sede_id,
            ListaEspera.fecha == fecha,
            ListaEspera.hora == hora,
            ListaEspera.estado.in_(ESTADOS_ACTIVOS),
        )
        return self._session.execute(consulta).first() is not None

    def cambiar_estado(self, entrada_id: int, estado: str, notificado_at=None) -> None:
        fila = self._session.get(ListaEspera, entrada_id)
        fila.estado = estado
        if notificado_at is not None:
            fila.notificado_at = notificado_at
        self._session.flush()

    def sedes_con_entradas_activas(self) -> list[int]:
        consulta = (
            select(ListaEspera.sede_id).where(ListaEspera.estado.in_(ESTADOS_ACTIVOS)).distinct()
            .order_by(ListaEspera.sede_id)
        )
        return [fila[0] for fila in self._session.execute(consulta).all()]

    def fechas_con_esperando(self, sede_id: int, desde: date) -> list[date]:
        consulta = (
            select(ListaEspera.fecha)
            .where(ListaEspera.sede_id == sede_id, ListaEspera.estado == ESPERANDO, ListaEspera.fecha >= desde)
            .distinct()
            .order_by(ListaEspera.fecha)
        )
        return [fila[0] for fila in self._session.execute(consulta).all()]

    def listar_vencidas(self, sede_id: int) -> list[dict]:
        consulta = (
            select(ListaEspera)
            .where(ListaEspera.sede_id == sede_id, ListaEspera.estado.in_(ESTADOS_ACTIVOS))
            .order_by(ListaEspera.created_at, ListaEspera.id)
            .with_for_update()
        )
        return [_a_dict(f) for f in self._session.execute(consulta).scalars()]
