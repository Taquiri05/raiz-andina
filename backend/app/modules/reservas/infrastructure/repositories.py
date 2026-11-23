"""Persistencia SQLAlchemy de mesas y reservas."""
from contextlib import contextmanager
from datetime import date, datetime

from sqlalchemy import case, or_

from app.models.cuenta import Cuenta
from app.models.mesa import Mesa
from app.models.parametro import Parametro
from app.models.reserva import Reserva
from app.models.sede import Sede
from app.models.usuario import Usuario


class RepositorioReservasSqlAlchemy:
    """Implementa los puertos del módulo sin filtrar ORM a la aplicación."""

    def __init__(self, session) -> None:
        self._session = session

    @contextmanager
    def transaccion(self):
        """Agrupa bloqueo, comprobación de solapes e inserción en un commit."""
        with self._session.begin():
            yield

    def obtener_parametro(self, clave: str, defecto: str) -> str:
        return Parametro.get_valor(clave, defecto)

    def sede_activa(self, sede_id: int) -> bool:
        return Sede.query.filter_by(id=sede_id, activa=True).first() is not None

    def horario_sede(self, sede_id: int):
        sede = self._session.get(Sede, sede_id)
        return (sede.hora_apertura, sede.hora_cierre) if sede else None

    def listar_mesas(
        self, solo_activas: bool = True, sede_id: int | None = None
    ) -> list[dict]:
        consulta = Mesa.query
        if solo_activas:
            consulta = consulta.filter_by(activo=True)
        if sede_id is not None:
            consulta = consulta.filter_by(sede_id=sede_id)
        return [mesa.to_dict() for mesa in consulta.order_by(Mesa.numero).all()]

    def obtener_mesa(self, mesa_id: int, sede_id: int | None = None) -> dict | None:
        consulta = Mesa.query.filter_by(id=mesa_id)
        if sede_id is not None:
            consulta = consulta.filter_by(sede_id=sede_id)
        mesa = consulta.first()
        return mesa.to_dict() if mesa else None

    def existe_numero_mesa(
        self, numero: int, sede_id: int, excluir_id: int | None = None
    ) -> bool:
        consulta = Mesa.query.filter_by(numero=numero, sede_id=sede_id)
        if excluir_id is not None:
            consulta = consulta.filter(Mesa.id != excluir_id)
        return consulta.first() is not None

    def crear_mesa(self, datos: dict, sede_id: int) -> dict:
        mesa = Mesa(
            sede_id=sede_id,
            numero=datos["numero"],
            capacidad=datos["capacidad"],
            tipo_ocasion=datos["tipo_ocasion"],
            activo=True,
        )
        self._session.add(mesa)
        self._session.commit()
        return mesa.to_dict()

    def actualizar_mesa(
        self, mesa_id: int, datos: dict, sede_id: int | None = None
    ) -> dict | None:
        consulta = Mesa.query.filter_by(id=mesa_id)
        if sede_id is not None:
            consulta = consulta.filter_by(sede_id=sede_id)
        mesa = consulta.first()
        if mesa is None:
            return None
        for campo in ("numero", "capacidad", "tipo_ocasion"):
            if campo in datos:
                setattr(mesa, campo, datos[campo])
        self._session.commit()
        return mesa.to_dict()

    def cambiar_estado_mesa(
        self, mesa_id: int, activo: bool, sede_id: int | None = None
    ) -> bool:
        consulta = Mesa.query.filter_by(id=mesa_id)
        if sede_id is not None:
            consulta = consulta.filter_by(sede_id=sede_id)
        mesa = consulta.first()
        if mesa is None:
            return False
        mesa.activo = activo
        self._session.commit()
        return True

    def listar_mesas_candidatas(
        self,
        sede_id: int,
        tipo_ocasion: str,
        capacidad_minima: int,
        *,
        bloquear: bool = False,
    ) -> list[dict]:
        consulta = (
            Mesa.query.filter(
                Mesa.sede_id == sede_id,
                Mesa.activo.is_(True),
                Mesa.tipo_ocasion == tipo_ocasion,
                Mesa.capacidad >= capacidad_minima,
            )
            # El orden estable evita que transacciones concurrentes bloqueen
            # las mismas filas en sentidos distintos.
            .order_by(Mesa.capacidad.asc(), Mesa.id.asc())
        )
        if bloquear:
            consulta = consulta.with_for_update()
        return [mesa.to_dict() for mesa in consulta.all()]

    def listar_reservas_activas(
        self, mesa_id: int, sede_id: int, fecha: date, *, bloquear: bool = False
    ) -> list[dict]:
        consulta = Reserva.query.filter(
            Reserva.mesa_id == mesa_id,
            Reserva.sede_id == sede_id,
            Reserva.fecha == fecha,
            Reserva.estado.notin_(("cancelada", "completada")),
        )
        if bloquear:
            consulta = consulta.with_for_update()
        return [
            {
                "id": reserva.id,
                "fecha": reserva.fecha,
                "hora": reserva.hora,
                "estado": reserva.estado,
            }
            for reserva in consulta.all()
        ]

    def existe_codigo(self, codigo: str) -> bool:
        return Reserva.query.filter_by(codigo_confirmacion=codigo).first() is not None

    def crear_reserva(self, datos: dict, mesa_id: int, codigo: str) -> dict:
        mesa = Mesa.query.filter_by(id=mesa_id, sede_id=datos["sede_id"]).first()
        if mesa is None:
            raise RuntimeError("La mesa dejó de existir o no pertenece a la sede.")
        reserva = Reserva(
            cliente_nombre=datos["cliente_nombre"],
            cliente_contacto=datos["cliente_contacto"],
            fecha=datos["fecha"],
            hora=datos["hora"],
            num_personas=datos["num_personas"],
            tipo_ocasion=datos["tipo_ocasion"],
            estado="pendiente",
            codigo_confirmacion=codigo,
            mesa_id=mesa_id,
            sede_id=datos["sede_id"],
            usuario_id=datos.get("usuario_id"),
            seguimiento_token_hash=datos.get("seguimiento_token_hash"),
        )
        self._session.add(reserva)
        # Hace visible una violación de integridad dentro de la transacción que
        # todavía posee los bloqueos FOR UPDATE.
        self._session.flush()
        return {
            "id": reserva.id,
            "codigo_confirmacion": reserva.codigo_confirmacion,
            "mesa": {"numero": mesa.numero},
            "fecha": reserva.fecha.isoformat(),
            "hora": str(reserva.hora),
            "estado": reserva.estado,
        }

    def listar_reservas(
        self,
        fecha: date | None = None,
        estado: str | None = None,
        sede_id: int | None = None,
    ) -> list[dict]:
        consulta = Reserva.query
        if fecha:
            consulta = consulta.filter_by(fecha=fecha)
        if estado:
            consulta = consulta.filter_by(estado=estado)
        if sede_id is not None:
            consulta = consulta.filter_by(sede_id=sede_id)
        resultado = []
        for reserva in consulta.order_by(Reserva.fecha, Reserva.hora).all():
            resultado.append(
                {
                    "id": reserva.id,
                    "cliente_nombre": reserva.cliente_nombre,
                    "fecha": reserva.fecha.isoformat(),
                    "hora": str(reserva.hora),
                    "estado": reserva.estado,
                    "codigo_confirmacion": reserva.codigo_confirmacion,
                    "num_personas": reserva.num_personas,
                    "mesa_id": reserva.mesa_id,
                    "mesa": {"numero": reserva.mesa.numero} if reserva.mesa else None,
                }
            )
        return resultado

    def mesa_en_uso(self, mesa_id: int) -> bool:
        mesa = Mesa.query.filter_by(id=mesa_id).first()
        if mesa is not None and mesa.estado == "OCUPADA":
            return True
        return Cuenta.query.filter_by(mesa_id=mesa_id, estado="ABIERTA").first() is not None

    def reservas_futuras_de_mesa(self, mesa_id: int, desde: datetime) -> list[dict]:
        filas = (
            Reserva.query.filter(
                Reserva.mesa_id == mesa_id,
                Reserva.estado.in_(("pendiente", "confirmada")),
                Reserva.fecha >= desde.date(),
            )
            .order_by(Reserva.fecha, Reserva.hora)
            .all()
        )
        return [
            {"id": r.id, "fecha": r.fecha, "hora": r.hora, "codigo_confirmacion": r.codigo_confirmacion}
            for r in filas
            if datetime.combine(r.fecha, r.hora) >= desde
        ]

    def listar_agenda(
        self,
        sede_id: int | None,
        desde: date | None,
        hasta: date | None,
        anteriores: bool,
        estado: str | None,
        busqueda: str | None,
        desplazamiento: int,
        limite: int,
    ) -> tuple[int, list[dict]]:
        consulta = Reserva.query
        if sede_id is not None:
            consulta = consulta.filter(Reserva.sede_id == sede_id)
        if desde:
            consulta = consulta.filter(Reserva.fecha >= desde)
        if hasta:
            consulta = consulta.filter(Reserva.fecha <= hasta)
        if estado:
            consulta = consulta.filter(Reserva.estado == estado)
        if busqueda:
            escapado = busqueda.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            patron = "%" + escapado + "%"
            consulta = consulta.filter(
                or_(
                    Reserva.codigo_confirmacion.ilike(patron, escape="\\"),
                    Reserva.cliente_nombre.ilike(patron, escape="\\"),
                )
            )
        total = consulta.count()
        if anteriores:
            orden = (Reserva.fecha.desc(), Reserva.hora.desc(), Reserva.id.desc())
        else:
            # Las canceladas van al final de su día; el resto por hora ascendente (la más próxima arriba).
            orden = (Reserva.fecha.asc(), case((Reserva.estado == "cancelada", 1), else_=0), Reserva.hora.asc(), Reserva.id.asc())
        filas = consulta.order_by(*orden).offset(desplazamiento).limit(limite).all()
        return total, [
            {
                "id": r.id,
                "codigo_confirmacion": r.codigo_confirmacion,
                "cliente_nombre": r.cliente_nombre,
                "cliente_contacto": r.cliente_contacto,
                "fecha": r.fecha.isoformat(),
                "hora": str(r.hora),
                "num_personas": r.num_personas,
                "tipo_ocasion": r.tipo_ocasion,
                "estado": r.estado,
                "sede_id": r.sede_id,
                "mesa": {"numero": r.mesa.numero, "capacidad": r.mesa.capacidad} if r.mesa else None,
            }
            for r in filas
        ]

    def obtener_reserva(
        self, reserva_id: int, sede_id: int | None = None
    ) -> dict | None:
        consulta = Reserva.query.filter_by(id=reserva_id)
        if sede_id is not None:
            consulta = consulta.filter_by(sede_id=sede_id)
        reserva = consulta.first()
        return reserva.to_dict(include_mesa=True) if reserva else None

    def obtener_reserva_por_codigo(self, codigo: str) -> dict | None:
        reserva = Reserva.query.filter_by(codigo_confirmacion=codigo).first()
        if reserva is None:
            return None
        return {
            "id": reserva.id,
            "fecha": reserva.fecha,
            "hora": reserva.hora,
            "estado": reserva.estado,
            "codigo_confirmacion": reserva.codigo_confirmacion,
            "num_personas": reserva.num_personas,
            "tipo_ocasion": reserva.tipo_ocasion,
            "sede_id": reserva.sede_id,
            "cliente_nombre": reserva.cliente_nombre,
            "cliente_contacto": reserva.cliente_contacto,
            "mesa_numero": reserva.mesa.numero if reserva.mesa else None,
            # Solo para autorizar: la capa de aplicación nunca los devuelve al cliente.
            "usuario_id": reserva.usuario_id,
            "seguimiento_token_hash": reserva.seguimiento_token_hash,
        }

    def datos_para_aviso(self, reserva_id: int) -> dict | None:
        reserva = self._session.get(Reserva, reserva_id)
        if reserva is None:
            return None
        return {
            "reserva_id": reserva.id,
            "sede_id": reserva.sede_id,
            "usuario_id": reserva.usuario_id,
            "estado": reserva.estado,
            "fecha": reserva.fecha.isoformat(),
            "hora": str(reserva.hora),
            "mesa_numero": reserva.mesa.numero if reserva.mesa else None,
        }

    def obtener_perfil_cliente(self, usuario_id: int) -> dict | None:
        usuario = self._session.get(Usuario, usuario_id)
        if usuario is None:
            return None
        return {"nombre": usuario.nombre, "telefono": usuario.telefono}

    def listar_reservas_de_usuario(
        self, usuario_id: int, pagina: int, por_pagina: int
    ) -> tuple[int, list[dict]]:
        consulta = Reserva.query.filter_by(usuario_id=usuario_id)
        total = consulta.count()
        filas = (
            consulta.order_by(Reserva.fecha.desc(), Reserva.hora.desc(), Reserva.id.desc())
            .offset((pagina - 1) * por_pagina)
            .limit(por_pagina)
            .all()
        )
        return total, [
            {
                "id": r.id,
                "codigo_confirmacion": r.codigo_confirmacion,
                "estado": r.estado,
                "fecha": r.fecha,
                "hora": r.hora,
                "num_personas": r.num_personas,
                "tipo_ocasion": r.tipo_ocasion,
                "sede_id": r.sede_id,
                "mesa_numero": r.mesa.numero if r.mesa else None,
                "cliente_nombre": r.cliente_nombre,
                "cliente_contacto": r.cliente_contacto,
            }
            for r in filas
        ]

    def actualizar_estado_reserva(
        self, reserva_id: int, estado: str, sede_id: int | None = None
    ) -> dict | None:
        consulta = Reserva.query.filter_by(id=reserva_id)
        if sede_id is not None:
            consulta = consulta.filter_by(sede_id=sede_id)
        reserva = consulta.first()
        if reserva is None:
            return None
        reserva.estado = estado
        self._session.commit()
        return reserva.to_dict(include_mesa=True)

    def marcar_asistio(self, reserva_id: int, sede_id: int | None = None) -> dict | None:
        consulta = Reserva.query.filter_by(id=reserva_id)
        if sede_id is not None:
            consulta = consulta.filter_by(sede_id=sede_id)
        reserva = consulta.with_for_update().first()
        if reserva is None:
            return None
        mesa = Mesa.query.filter_by(id=reserva.mesa_id).with_for_update().one()
        reserva.estado = "asistio"
        mesa.estado = "OCUPADA"
        self._session.commit()
        return {
            "id": reserva.id,
            "estado": reserva.estado,
            "sede_id": reserva.sede_id,
            "mesa_id": mesa.id,
            "mesa_numero": mesa.numero,
        }

    def listar_sin_llegada(self, hasta_fecha: date) -> list[dict]:
        reservas = Reserva.query.filter(
            Reserva.estado.in_(("pendiente", "confirmada")), Reserva.fecha <= hasta_fecha
        ).all()
        return [
            {"id": r.id, "fecha": r.fecha, "hora": r.hora, "estado": r.estado} for r in reservas
        ]

    def cancelar_no_show(self, reserva_ids: list[int]) -> int:
        if not reserva_ids:
            return 0
        reservas = (
            Reserva.query.filter(
                Reserva.id.in_(reserva_ids), Reserva.estado.in_(("pendiente", "confirmada"))
            )
            .with_for_update()
            .all()
        )
        for reserva in reservas:
            reserva.estado = "cancelada"
        self._session.commit()
        return len(reservas)
