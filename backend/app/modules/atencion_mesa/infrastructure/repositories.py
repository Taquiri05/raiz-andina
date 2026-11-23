"""Adaptadores SQLAlchemy de Atención en mesa.

Ninguno confirma la transacción: lo hace la unidad de trabajo del caso de uso.
"""
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models.cuenta import Cuenta
from app.models.detalle_pedido import DetallePedido
from app.models.mesa import Mesa
from app.models.pago import Pago
from app.models.parametro import Parametro
from app.models.pedido import Pedido
from app.models.pedido_historial_estado import PedidoHistorialEstado
from app.models.producto import Producto
from app.models.reserva import Reserva
from app.modules.atencion_mesa.domain.reglas import MESA_CON_CUENTA, ErrorAtencionMesa


class MesasSqlAlchemy:
    def __init__(self, session: Any) -> None:
        self._session = session

    def listar(self, sede_id: int) -> list[dict[str, Any]]:
        mesas = self._session.execute(
            select(Mesa).where(Mesa.sede_id == sede_id, Mesa.activo.is_(True)).order_by(Mesa.numero)
        ).scalars()
        return [mesa.to_dict() for mesa in mesas]

    def obtener(self, mesa_id: int, *, bloquear: bool = False) -> dict[str, Any] | None:
        consulta = select(Mesa).where(Mesa.id == mesa_id)
        if bloquear:
            consulta = consulta.with_for_update()
        mesa = self._session.execute(consulta).scalar_one_or_none()
        return mesa.to_dict() if mesa else None

    def cambiar_estado(self, mesa_id: int, estado: str) -> None:
        mesa = self._session.get(Mesa, mesa_id)
        mesa.estado = estado
        self._session.flush()

    def ids_activas(self) -> list[int]:
        return list(
            self._session.execute(
                select(Mesa.id).where(Mesa.activo.is_(True)).order_by(Mesa.id)
            ).scalars()
        )


def _cuenta_dict(cuenta: Cuenta, mesa_numero: int | None) -> dict[str, Any]:
    return {
        "id": cuenta.id,
        "sede_id": cuenta.sede_id,
        "mesa_id": cuenta.mesa_id,
        "mesa_numero": mesa_numero,
        "mozo_id": cuenta.mozo_id,
        "reserva_id": cuenta.reserva_id,
        "estado": cuenta.estado,
        "total": cuenta.total,
        "abierta_at": cuenta.abierta_at,
        "cerrada_at": cuenta.cerrada_at,
    }


class CuentasSqlAlchemy:
    def __init__(self, session: Any) -> None:
        self._session = session

    def _con_mesa(self, consulta):
        return self._session.execute(
            consulta.add_columns(Mesa.numero).join(Mesa, Mesa.id == Cuenta.mesa_id)
        ).all()

    def abierta_de_mesa(self, mesa_id: int) -> dict[str, Any] | None:
        filas = self._con_mesa(
            select(Cuenta).where(Cuenta.mesa_id == mesa_id, Cuenta.estado == "ABIERTA")
        )
        return _cuenta_dict(filas[0][0], filas[0][1]) if filas else None

    def de_reserva(self, reserva_id: int) -> dict[str, Any] | None:
        filas = self._con_mesa(select(Cuenta).where(Cuenta.reserva_id == reserva_id))
        return _cuenta_dict(filas[0][0], filas[0][1]) if filas else None

    def crear(
        self, sede_id: int, mesa_id: int, mozo_id: int, reserva_id: int | None, ahora: datetime
    ) -> dict[str, Any]:
        cuenta = Cuenta(
            sede_id=sede_id, mesa_id=mesa_id, mozo_id=mozo_id, reserva_id=reserva_id,
            estado="ABIERTA", total=Decimal("0.00"), abierta_at=ahora,
        )
        self._session.add(cuenta)
        try:
            # El índice único funcional uq_cuenta_abierta_por_mesa es la última defensa.
            self._session.flush()
        except IntegrityError as error:
            raise ErrorAtencionMesa(
                "La mesa ya tiene una cuenta abierta.", 409, codigo=MESA_CON_CUENTA
            ) from error
        numero = self._session.execute(select(Mesa.numero).where(Mesa.id == mesa_id)).scalar_one()
        return _cuenta_dict(cuenta, numero)

    def obtener(self, cuenta_id: int, *, bloquear: bool = False) -> dict[str, Any] | None:
        consulta = select(Cuenta).where(Cuenta.id == cuenta_id)
        if bloquear:
            consulta = consulta.with_for_update()
        filas = self._con_mesa(consulta)
        return _cuenta_dict(filas[0][0], filas[0][1]) if filas else None

    def listar(
        self, sede_id: int, estado: str | None, mozo_id: int | None
    ) -> list[dict[str, Any]]:
        consulta = select(Cuenta).where(Cuenta.sede_id == sede_id)
        if estado:
            consulta = consulta.where(Cuenta.estado == estado)
        if mozo_id is not None:
            consulta = consulta.where(Cuenta.mozo_id == mozo_id)
        consulta = consulta.order_by(Cuenta.abierta_at.desc(), Cuenta.id.desc())
        return [_cuenta_dict(c, numero) for c, numero in self._con_mesa(consulta)]

    def guardar_total(self, cuenta_id: int, total: Decimal) -> None:
        self._session.get(Cuenta, cuenta_id).total = total
        self._session.flush()

    def cerrar(self, cuenta_id: int, total: Decimal, ahora: datetime) -> None:
        cuenta = self._session.get(Cuenta, cuenta_id)
        cuenta.estado = "CERRADA"
        cuenta.total = total
        cuenta.cerrada_at = ahora
        self._session.flush()

    def mesas_con_cuenta_abierta(self) -> set[int]:
        return set(
            self._session.execute(select(Cuenta.mesa_id).where(Cuenta.estado == "ABIERTA")).scalars()
        )


class ReservasMesaSqlAlchemy:
    ESTADOS_VIGENTES = ("confirmada", "asistio")

    def __init__(self, session: Any) -> None:
        self._session = session

    @staticmethod
    def _dict(reserva: Reserva) -> dict[str, Any]:
        return {
            "id": reserva.id,
            "sede_id": reserva.sede_id,
            "mesa_id": reserva.mesa_id,
            "fecha": reserva.fecha,
            "hora": reserva.hora,
            "estado": reserva.estado,
            "cliente_nombre": reserva.cliente_nombre,
            "num_personas": reserva.num_personas,
        }

    def vigentes_de_mesa(self, mesa_id: int, hoy: date) -> list[dict[str, Any]]:
        reservas = self._session.execute(
            select(Reserva)
            .where(
                Reserva.mesa_id == mesa_id,
                Reserva.fecha == hoy,
                Reserva.estado.in_(self.ESTADOS_VIGENTES),
            )
            .order_by(Reserva.hora)
        ).scalars()
        return [self._dict(r) for r in reservas]

    def vigentes_de_hoy(self, hoy: date) -> list[dict[str, Any]]:
        reservas = self._session.execute(
            select(Reserva)
            .where(Reserva.fecha == hoy, Reserva.estado.in_(self.ESTADOS_VIGENTES))
            .order_by(Reserva.hora)
        ).scalars()
        return [self._dict(r) for r in reservas]

    def obtener(self, reserva_id: int) -> dict[str, Any] | None:
        reserva = self._session.get(Reserva, reserva_id)
        return self._dict(reserva) if reserva else None

    def completar(self, reserva_id: int) -> None:
        self._session.get(Reserva, reserva_id).estado = "completada"
        self._session.flush()


def _pedido_dict(pedido: Pedido, con_items: bool = False) -> dict[str, Any]:
    datos = {
        "id": pedido.id,
        "codigo": pedido.codigo,
        "sede_id": pedido.sede_id,
        "cuenta_id": pedido.cuenta_id,
        "mesa_id": pedido.mesa_id,
        "mozo_id": pedido.mozo_id,
        "estado": pedido.estado,
        "estado_pago": pedido.estado_pago,
        "total": pedido.total,
        "notas": pedido.notas,
        "enviado_cocina_at": pedido.enviado_cocina_at,
    }
    if con_items:
        datos["items"] = [
            {
                "nombre_producto": d.nombre_producto,
                "cantidad": d.cantidad,
                "precio_unitario": d.precio_unitario,
                "nota": d.nota,
            }
            for d in pedido.detalles
        ]
    return datos


class PedidosMesaSqlAlchemy:
    def __init__(self, session: Any) -> None:
        self._session = session

    def _codigo_unico(self) -> str:
        codigo = Pedido.generar_codigo()
        while self._session.execute(select(Pedido.id).where(Pedido.codigo == codigo)).first():
            codigo = Pedido.generar_codigo()
        return codigo

    def _validar_items(self, items: list[dict], sede_id: int) -> list[dict]:
        validados, problemas = [], []
        for item in items:
            producto = self._session.get(Producto, item["producto_id"])
            if producto is None:
                problemas.append({"producto_id": item["producto_id"], "motivo": "No encontrado."})
            elif producto.sede_id != sede_id:
                problemas.append(
                    {"producto_id": item["producto_id"], "motivo": "No pertenece a la sede."}
                )
            elif not producto.disponible:
                problemas.append(
                    {"producto_id": item["producto_id"],
                     "motivo": f"'{producto.nombre}' no está disponible."}
                )
            else:
                validados.append(
                    {
                        "producto_id": producto.id,
                        "nombre_producto": producto.nombre,
                        "cantidad": item["cantidad"],
                        "precio_unitario": producto.precio,
                        "nota": item.get("nota"),
                    }
                )
        if problemas:
            raise ErrorAtencionMesa(
                "Uno o más productos no están disponibles para el pedido.",
                422,
                datos={"detalles": problemas},
            )
        return validados

    def crear_en_mesa(
        self, cuenta: dict[str, Any], items: list[dict[str, Any]], notas: str | None, ahora: datetime
    ) -> dict[str, Any]:
        validados = self._validar_items(items, cuenta["sede_id"])
        subtotal = sum(
            (Decimal(str(i["precio_unitario"])) * i["cantidad"] for i in validados), Decimal("0")
        ).quantize(Decimal("0.01"))
        pedido = Pedido(
            codigo=self._codigo_unico(),
            sede_id=cuenta["sede_id"],
            modalidad="EN_MESA",
            estado="RECIBIDO",
            estado_pago="PENDIENTE",
            subtotal=subtotal,
            descuento=Decimal("0.00"),
            costo_delivery=Decimal("0.00"),
            total=subtotal,
            notas=notas,
            mesa_id=cuenta["mesa_id"],
            mozo_id=cuenta["mozo_id"],
            cuenta_id=cuenta["id"],
            estado_cambiado_at=ahora,
            created_at=ahora,
        )
        for item in validados:
            pedido.detalles.append(
                DetallePedido(
                    producto_id=item["producto_id"],
                    nombre_producto=item["nombre_producto"],
                    precio_unitario=item["precio_unitario"],
                    cantidad=item["cantidad"],
                    nota=item["nota"],
                )
            )
        self._session.add(pedido)
        self._session.flush()
        self._session.add(
            PedidoHistorialEstado(
                pedido_id=pedido.id, estado_anterior=None, estado_nuevo="RECIBIDO",
                usuario_id=cuenta["mozo_id"],
            )
        )
        self._session.flush()
        return _pedido_dict(pedido, con_items=True)

    def obtener(self, pedido_id: int, *, bloquear: bool = False) -> dict[str, Any] | None:
        consulta = select(Pedido).where(Pedido.id == pedido_id, Pedido.modalidad == "EN_MESA")
        if bloquear:
            consulta = consulta.with_for_update()
        pedido = self._session.execute(consulta).unique().scalar_one_or_none()
        return _pedido_dict(pedido, con_items=True) if pedido else None

    def de_cuenta(self, cuenta_id: int) -> list[dict[str, Any]]:
        pedidos = (
            self._session.execute(
                select(Pedido).where(Pedido.cuenta_id == cuenta_id).order_by(Pedido.id)
            )
            .unique()
            .scalars()
        )
        return [_pedido_dict(p, con_items=True) for p in pedidos]

    def marcar_enviado(self, pedido_id: int, ahora: datetime, actor_id: int) -> None:
        pedido = self._session.get(Pedido, pedido_id)
        pedido.enviado_cocina_at = ahora
        # La espera de cocina corre desde el envío (alerta de demora, RF-PED-11).
        pedido.estado_cambiado_at = ahora
        self._session.flush()

    def marcar_cancelado(self, pedido_id: int, motivo: str, actor_id: int, ahora: datetime) -> None:
        pedido = self._session.get(Pedido, pedido_id)
        anterior = pedido.estado
        pedido.estado = "CANCELADO"
        pedido.cancelado_motivo = motivo
        pedido.estado_cambiado_at = ahora
        self._session.add(
            PedidoHistorialEstado(
                pedido_id=pedido_id, estado_anterior=anterior, estado_nuevo="CANCELADO",
                usuario_id=actor_id,
            )
        )
        self._session.flush()

    def marcar_pagado(self, pedido_id: int, ahora: datetime) -> None:
        pedido = self._session.get(Pedido, pedido_id)
        pedido.estado_pago = "CONFIRMADO"
        pedido.pagado_at = ahora
        self._session.flush()


class InventarioMesaAdaptador:
    """Descuenta y revierte stock dentro de la UoW del caso de uso."""

    def __init__(self, session: Any, operaciones_inventario: Any) -> None:
        self._session = session
        self._operaciones = operaciones_inventario

    def descontar(self, pedido_id: int) -> dict[str, Any]:
        pedido = self._session.get(Pedido, pedido_id)
        return self._operaciones.descontar_por_venta(pedido)

    def revertir(self, pedido_id: int, actor_id: int) -> None:
        pedido = self._session.get(Pedido, pedido_id)
        self._operaciones.revertir_venta(pedido, actor_id)


class PagosMesaSqlAlchemy:
    def __init__(self, session: Any) -> None:
        self._session = session

    def registrar_cobro_presencial(
        self, pedido_id: int, cuenta_id: int, monto: Decimal, metodo: str, ahora: datetime
    ) -> int:
        pago = Pago(
            pedido_id=pedido_id, metodo=metodo, canal="PRESENCIAL", cuenta_id=cuenta_id,
            monto=monto, estado="CONFIRMADO", confirmado_at=ahora,
        )
        self._session.add(pago)
        self._session.flush()
        return pago.id


class ParametrosSqlAlchemy:
    def obtener(self, clave: str, defecto: str) -> str:
        return Parametro.get_valor(clave, defecto)
