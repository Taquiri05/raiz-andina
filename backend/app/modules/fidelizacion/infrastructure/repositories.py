"""Adaptadores SQLAlchemy de Fidelización. Ninguno confirma la transacción."""
from datetime import datetime
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.models.fidelizacion import CatalogoCupon, CuentaFidelizacion, Cupon, MovimientoPuntos
from app.models.parametro import Parametro
from app.models.pedido import Pedido
from app.models.usuario import Usuario


class CuentasFidelizacionSqlAlchemy:
    def __init__(self, session: Any) -> None:
        self._session = session

    @staticmethod
    def _dict(cuenta: CuentaFidelizacion) -> dict[str, Any]:
        return {
            "usuario_id": cuenta.usuario_id,
            "saldo_puntos": cuenta.saldo_puntos,
            "puntos_12_meses": cuenta.puntos_12_meses,
            "nivel": cuenta.nivel,
            "nivel_actualizado_at": cuenta.nivel_actualizado_at,
        }

    def _bloqueada(self, usuario_id: int) -> CuentaFidelizacion | None:
        return self._session.execute(
            select(CuentaFidelizacion)
            .where(CuentaFidelizacion.usuario_id == usuario_id)
            .with_for_update()
        ).scalar_one_or_none()

    def obtener_o_crear(self, usuario_id: int, ahora: datetime) -> dict[str, Any]:
        """Devuelve la cuenta bloqueada; si no existe, la crea sin condiciones de carrera.

        Un SELECT ... FOR UPDATE sobre una fila inexistente toma bloqueos de hueco y
        un INSERT que choca toma un bloqueo compartido que luego se ve obligado a
        "subir" a exclusivo: con eventos simultáneos del mismo cliente ambos
        terminan en deadlock. INSERT ... ON DUPLICATE KEY (o su equivalente) toma el
        bloqueo exclusivo desde el principio y serializa a los competidores.
        """
        valores = dict(
            usuario_id=usuario_id, saldo_puntos=0, puntos_12_meses=0, nivel="BRONCE", updated_at=ahora
        )
        dialecto = self._session.get_bind().dialect.name
        if dialecto == "mysql":
            from sqlalchemy.dialects.mysql import insert as insertar

            sentencia = insertar(CuentaFidelizacion).values(**valores).on_duplicate_key_update(
                usuario_id=CuentaFidelizacion.usuario_id
            )
        else:
            from sqlalchemy.dialects.sqlite import insert as insertar

            sentencia = insertar(CuentaFidelizacion).values(**valores).on_conflict_do_nothing()
        self._session.execute(sentencia)
        return self._dict(self._bloqueada(usuario_id))

    def lectura(self, usuario_id: int) -> dict[str, Any] | None:
        cuenta = self._session.get(CuentaFidelizacion, usuario_id)
        return self._dict(cuenta) if cuenta else None

    def guardar(
        self, usuario_id: int, saldo: int, puntos_12_meses: int, nivel: str, nivel_cambio_at: datetime | None
    ) -> None:
        cuenta = self._session.get(CuentaFidelizacion, usuario_id)
        cuenta.saldo_puntos = saldo
        cuenta.puntos_12_meses = puntos_12_meses
        cuenta.nivel = nivel
        if nivel_cambio_at is not None:
            cuenta.nivel_actualizado_at = nivel_cambio_at
        self._session.flush()

    def ids(self) -> list[int]:
        return list(self._session.execute(select(CuentaFidelizacion.usuario_id)).scalars())


class MovimientosPuntosSqlAlchemy:
    def __init__(self, session: Any) -> None:
        self._session = session

    def registrar_si_nuevo(
        self, usuario_id: int, tipo: str, puntos: int, ahora: datetime, *,
        pedido_id: int | None = None, cupon_id: int | None = None, descripcion: str | None = None,
    ) -> bool:
        """El UNIQUE(pedido_id, tipo) decide la carrera entre procesos."""
        try:
            with self._session.begin_nested():
                self._session.add(
                    MovimientoPuntos(
                        usuario_id=usuario_id, tipo=tipo, puntos=puntos, pedido_id=pedido_id,
                        cupon_id=cupon_id, descripcion=descripcion, created_at=ahora,
                    )
                )
        except IntegrityError:
            return False
        return True

    def obtener_de_pedido(self, pedido_id: int, tipo: str) -> dict[str, Any] | None:
        mov = self._session.execute(
            select(MovimientoPuntos).where(
                MovimientoPuntos.pedido_id == pedido_id, MovimientoPuntos.tipo == tipo
            )
        ).scalar_one_or_none()
        return None if mov is None else {"id": mov.id, "usuario_id": mov.usuario_id, "puntos": mov.puntos}

    def listar(self, usuario_id: int, pagina: int, por_pagina: int) -> dict[str, Any]:
        total = self._session.execute(
            select(func.count()).select_from(MovimientoPuntos).where(MovimientoPuntos.usuario_id == usuario_id)
        ).scalar_one()
        filas = self._session.execute(
            select(MovimientoPuntos)
            .where(MovimientoPuntos.usuario_id == usuario_id)
            .order_by(MovimientoPuntos.created_at.desc(), MovimientoPuntos.id.desc())
            .limit(por_pagina)
            .offset((pagina - 1) * por_pagina)
        ).scalars()
        return {
            "items": [
                {"id": m.id, "tipo": m.tipo, "puntos": m.puntos, "descripcion": m.descripcion,
                 "pedido_id": m.pedido_id, "created_at": m.created_at}
                for m in filas
            ],
            "total": total,
            "pagina": pagina,
            "por_pagina": por_pagina,
            "paginas": max((total + por_pagina - 1) // por_pagina, 1),
        }

    def puntos_netos_desde(self, usuario_id: int, desde: datetime) -> int:
        return int(
            self._session.execute(
                select(func.coalesce(func.sum(MovimientoPuntos.puntos), 0)).where(
                    MovimientoPuntos.usuario_id == usuario_id,
                    MovimientoPuntos.tipo.in_(("GANADO", "REVERTIDO")),
                    MovimientoPuntos.created_at >= desde,
                )
            ).scalar_one()
        )


def _item_dict(item: CatalogoCupon) -> dict[str, Any]:
    return {
        "id": item.id, "nombre": item.nombre, "puntos_requeridos": item.puntos_requeridos,
        "tipo_descuento": item.tipo_descuento, "valor": item.valor,
        "monto_minimo_pedido": item.monto_minimo_pedido, "vigencia_dias": item.vigencia_dias,
        "nivel_minimo": item.nivel_minimo, "activo": item.activo,
    }


class CatalogoSqlAlchemy:
    def __init__(self, session: Any) -> None:
        self._session = session

    def listar(self, solo_activos: bool) -> list[dict[str, Any]]:
        consulta = select(CatalogoCupon).order_by(CatalogoCupon.puntos_requeridos, CatalogoCupon.id)
        if solo_activos:
            consulta = consulta.where(CatalogoCupon.activo.is_(True))
        return [_item_dict(i) for i in self._session.execute(consulta).scalars()]

    def obtener(self, catalogo_id: int) -> dict[str, Any] | None:
        item = self._session.get(CatalogoCupon, catalogo_id)
        return _item_dict(item) if item else None

    def crear(self, datos: dict[str, Any]) -> dict[str, Any]:
        item = CatalogoCupon(**datos)
        self._session.add(item)
        self._session.flush()
        return _item_dict(item)

    def actualizar(self, catalogo_id: int, datos: dict[str, Any]) -> dict[str, Any] | None:
        item = self._session.get(CatalogoCupon, catalogo_id)
        if item is None:
            return None
        for campo, valor in datos.items():
            setattr(item, campo, valor)
        self._session.flush()
        return _item_dict(item)


def _cupon_dict(cupon: Cupon) -> dict[str, Any]:
    catalogo = cupon.catalogo
    return {
        "id": cupon.id, "codigo": cupon.codigo, "usuario_id": cupon.usuario_id,
        "catalogo_id": cupon.catalogo_id, "estado": cupon.estado, "vence_at": cupon.vence_at,
        "nombre": catalogo.nombre, "tipo_descuento": catalogo.tipo_descuento, "valor": catalogo.valor,
        "monto_minimo_pedido": catalogo.monto_minimo_pedido,
    }


class CuponesSqlAlchemy:
    def __init__(self, session: Any) -> None:
        self._session = session

    def existe_codigo(self, codigo: str) -> bool:
        return self._session.execute(select(Cupon.id).where(Cupon.codigo == codigo)).first() is not None

    def crear(
        self, usuario_id: int, catalogo_id: int, codigo: str, vence_at: datetime, ahora: datetime
    ) -> dict[str, Any]:
        cupon = Cupon(
            codigo=codigo, catalogo_id=catalogo_id, usuario_id=usuario_id, estado="DISPONIBLE",
            vence_at=vence_at, created_at=ahora,
        )
        self._session.add(cupon)
        self._session.flush()
        return _cupon_dict(cupon)

    def por_codigo(self, codigo: str) -> dict[str, Any] | None:
        cupon = self._session.execute(select(Cupon).where(Cupon.codigo == codigo)).unique().scalar_one_or_none()
        return _cupon_dict(cupon) if cupon else None

    def por_id(self, cupon_id: int) -> dict[str, Any] | None:
        cupon = self._session.get(Cupon, cupon_id)
        return _cupon_dict(cupon) if cupon else None

    def listar(self, usuario_id: int, estado: str | None) -> list[dict[str, Any]]:
        consulta = select(Cupon).where(Cupon.usuario_id == usuario_id).order_by(Cupon.created_at.desc(), Cupon.id.desc())
        if estado:
            consulta = consulta.where(Cupon.estado == estado)
        return [_cupon_dict(c) for c in self._session.execute(consulta).unique().scalars()]

    def marcar_usado(self, cupon_id: int) -> bool:
        resultado = self._session.execute(
            update(Cupon).where(Cupon.id == cupon_id, Cupon.estado == "DISPONIBLE").values(estado="USADO")
        )
        return resultado.rowcount == 1

    def cambiar_estado(self, cupon_id: int, estado: str) -> None:
        self._session.execute(update(Cupon).where(Cupon.id == cupon_id).values(estado=estado))
        self._session.flush()

    def vencer_los_expirados(self, ahora: datetime) -> int:
        resultado = self._session.execute(
            update(Cupon)
            .where(Cupon.estado == "DISPONIBLE", Cupon.vence_at <= ahora)
            .values(estado="VENCIDO")
        )
        return resultado.rowcount


class PedidosFidelizacionSqlAlchemy:
    """Lectura mínima del pedido para puntos; no importa nada del módulo Pedidos."""

    def __init__(self, session: Any) -> None:
        self._session = session

    def obtener_para_puntos(self, pedido_id: int) -> dict[str, Any] | None:
        fila = self._session.execute(
            select(
                Pedido.id, Pedido.codigo, Pedido.usuario_id, Pedido.total, Pedido.modalidad,
                Pedido.estado, Pedido.estado_pago, Pedido.cupon_id, Usuario.rol.label("rol_titular"),
            ).outerjoin(Usuario, Usuario.id == Pedido.usuario_id).where(Pedido.id == pedido_id)
        ).first()
        return None if fila is None else dict(fila._mapping)

    def liberar_cupon(self, pedido_id: int) -> None:
        self._session.execute(update(Pedido).where(Pedido.id == pedido_id).values(cupon_id=None))
        self._session.flush()


class ParametrosFidelizacionSqlAlchemy:
    def __init__(self, session: Any) -> None:
        self._session = session

    def todos(self) -> dict[str, str]:
        filas = self._session.execute(
            select(Parametro.clave, Parametro.valor).where(Parametro.sede_id.is_(None))
        ).all()
        return {clave: valor for clave, valor in filas}

    def guardar(self, valores: dict[str, str]) -> None:
        for clave, valor in valores.items():
            parametro = self._session.execute(
                select(Parametro).where(Parametro.clave == clave, Parametro.sede_id.is_(None))
            ).scalar_one_or_none()
            if parametro is None:
                self._session.add(Parametro(sede_id=None, clave=clave, valor=valor, descripcion="Fidelización"))
            else:
                parametro.valor = valor
        self._session.flush()
