"""Casos de uso de Atención en mesa (ADR-13).

Cada operación abre una única unidad de trabajo: lo que escribe se confirma
junto, el descuento de stock va dentro de la misma transacción que marca el
pedido como enviado, y los eventos solo se publican después del commit.
"""
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from app.core.application import Clock
from app.core.domain import DomainEvent
from app.core.domain.tiempo import a_columna, formatear_hora_12h
from app.modules.atencion_mesa.domain.reglas import (
    AVISO_RESERVA,
    MESA_CON_CUENTA,
    RESERVA_PENDIENTE,
    VENTANA_AVISO_RESERVA_MIN,
    Actor,
    ErrorAtencionMesa,
    estado_mesa_esperado,
    evento_cuenta_abierta,
    evento_cuenta_cerrada,
    evento_mesa_estado,
    exigir_dueno_de_la_cuenta,
    exigir_misma_sede,
    exigir_mozo,
    exigir_personal_de_sala,
    fin_de_reserva,
    pedidos_que_impiden_cerrar,
    puede_cancelar_pedido,
    reserva_en_ventana,
    total_de_cuenta,
    validar_metodo_de_cobro,
)

from .ports import Auditar, AtencionMesaUnitOfWork, AtencionMesaUowFactory

DURACION_RESERVA_DEFECTO_MIN = 90


def _minutos(valor: Any, defecto: int) -> int:
    try:
        minutos = int(str(valor).strip())
    except (TypeError, ValueError):
        return defecto
    return minutos if minutos > 0 else defecto


def _numero(valor: Any) -> float:
    return float(Decimal(str(valor)))


def _iso(valor: datetime | None) -> str | None:
    return valor.isoformat() if valor else None


class ServicioAtencionMesa:
    """Orquesta mesas, cuentas, pedidos en mesa y cobro presencial."""

    def __init__(
        self, uow_factory: AtencionMesaUowFactory, clock: Clock, auditar: Auditar | None = None
    ) -> None:
        self._uow_factory = uow_factory
        self._clock = clock
        self._auditar = auditar or (lambda *args, **kwargs: None)

    # ------------------------------------------------------------------ util
    def _ahora(self) -> datetime:
        return a_columna(self._clock.now())

    def _duracion_min(self, uow: AtencionMesaUnitOfWork) -> int:
        return _minutos(
            uow.parametros.obtener("reserva_duracion_min", str(DURACION_RESERVA_DEFECTO_MIN)),
            DURACION_RESERVA_DEFECTO_MIN,
        )

    def _asistio_vigente(
        self, uow: AtencionMesaUnitOfWork, reservas: list[dict], ahora: datetime, duracion: int
    ) -> dict | None:
        for reserva in reservas:
            if reserva["estado"] != "asistio":
                continue
            if fin_de_reserva(reserva["fecha"], reserva["hora"], duracion) <= ahora:
                continue
            if uow.cuentas.de_reserva(reserva["id"]) is None:
                return reserva
        return None

    def _estado_esperado(self, uow: AtencionMesaUnitOfWork, mesa_id: int, ahora: datetime) -> str:
        duracion = self._duracion_min(uow)
        reservas = uow.reservas.vigentes_de_mesa(mesa_id, ahora.date())
        return estado_mesa_esperado(
            cuenta_abierta=uow.cuentas.abierta_de_mesa(mesa_id) is not None,
            reserva_asistio_vigente=self._asistio_vigente(uow, reservas, ahora, duracion) is not None,
            reserva_proxima=any(
                reserva_en_ventana(r, ahora, VENTANA_AVISO_RESERVA_MIN) for r in reservas
            ),
        )

    def _sincronizar_mesa(
        self, uow: AtencionMesaUnitOfWork, mesa: dict, ahora: datetime
    ) -> str:
        """Lleva el estado mostrado al que dictan cuentas y reservas."""
        esperado = self._estado_esperado(uow, mesa["id"], ahora)
        if esperado != mesa["estado"]:
            uow.mesas.cambiar_estado(mesa["id"], esperado)
            uow.events.add(
                evento_mesa_estado(mesa["sede_id"], mesa["id"], mesa["numero"], esperado)
            )
        return esperado

    @staticmethod
    def _aviso_cuenta(sede_id: int, cuenta_id: int) -> DomainEvent:
        return DomainEvent("cuenta_actualizada", {"sede_id": sede_id, "cuenta_id": cuenta_id})

    @staticmethod
    def _json_pedido(pedido: dict) -> dict:
        return {
            "id": pedido["id"],
            "codigo": pedido["codigo"],
            "estado": pedido["estado"],
            "total": _numero(pedido["total"]),
            "enviado_cocina_at": _iso(pedido.get("enviado_cocina_at")),
            "notas": pedido.get("notas"),
            "items": [
                {
                    "nombre_producto": item["nombre_producto"],
                    "cantidad": item["cantidad"],
                    "precio_unitario": _numero(item["precio_unitario"]),
                    "nota": item.get("nota"),
                }
                for item in pedido.get("items", [])
            ],
        }

    def _json_cuenta(self, cuenta: dict, pedidos: list[dict] | None = None) -> dict:
        resultado = {
            "id": cuenta["id"],
            "sede_id": cuenta["sede_id"],
            "mesa_id": cuenta["mesa_id"],
            "mesa_numero": cuenta.get("mesa_numero"),
            "mozo_id": cuenta["mozo_id"],
            "reserva_id": cuenta.get("reserva_id"),
            "estado": cuenta["estado"],
            "total": _numero(cuenta["total"]),
            "abierta_at": _iso(cuenta["abierta_at"]),
            "cerrada_at": _iso(cuenta.get("cerrada_at")),
        }
        if pedidos is not None:
            resultado["pedidos"] = [self._json_pedido(p) for p in pedidos]
        return resultado

    def _cuenta_operable(
        self, uow: AtencionMesaUnitOfWork, actor: Actor, cuenta_id: int
    ) -> dict:
        cuenta = uow.cuentas.obtener(cuenta_id, bloquear=True)
        if cuenta is None:
            raise ErrorAtencionMesa("Cuenta no encontrada.", 404)
        exigir_misma_sede(actor, cuenta["sede_id"])
        exigir_dueno_de_la_cuenta(actor, cuenta["mozo_id"])
        if cuenta["estado"] != "ABIERTA":
            raise ErrorAtencionMesa("La cuenta ya está cerrada.", 409)
        return cuenta

    def _pedido_operable(self, uow: AtencionMesaUnitOfWork, actor: Actor, pedido_id: int) -> dict:
        pedido = uow.pedidos.obtener(pedido_id, bloquear=True)
        if pedido is None or pedido.get("cuenta_id") is None:
            raise ErrorAtencionMesa("Pedido no encontrado.", 404)
        exigir_misma_sede(actor, pedido["sede_id"])
        exigir_dueno_de_la_cuenta(actor, pedido["mozo_id"])
        return pedido

    # --------------------------------------------------------------- consultas
    def listar_mesas(self, actor: Actor) -> list[dict]:
        """HU-53 CA1: mesas de la sede con su estado y cuenta abierta."""
        exigir_personal_de_sala(actor)
        ahora = self._ahora()
        with self._uow_factory() as uow:
            mesas = uow.mesas.listar(actor.sede_id)
            abiertas = {c["mesa_id"]: c for c in uow.cuentas.listar(actor.sede_id, "ABIERTA", None)}
            duracion = self._duracion_min(uow)
            por_mesa: dict[int, list[dict]] = {}
            for reserva in uow.reservas.vigentes_de_hoy(ahora.date()):
                por_mesa.setdefault(reserva["mesa_id"], []).append(reserva)
            resultado = []
            for mesa in mesas:
                cuenta = abiertas.get(mesa["id"])
                reservas = por_mesa.get(mesa["id"], [])
                proxima = next(
                    (r for r in reservas if reserva_en_ventana(r, ahora, VENTANA_AVISO_RESERVA_MIN)),
                    None,
                )
                asistio = self._asistio_vigente(uow, reservas, ahora, duracion)
                resultado.append(
                    {
                        "id": mesa["id"],
                        "numero": mesa["numero"],
                        "capacidad": mesa["capacidad"],
                        "estado": mesa["estado"],
                        "cuenta": (
                            {
                                "id": cuenta["id"],
                                "mozo_id": cuenta["mozo_id"],
                                "total": _numero(cuenta["total"]),
                                "abierta_at": _iso(cuenta["abierta_at"]),
                            }
                            if cuenta
                            else None
                        ),
                        "reserva_proxima": (
                            {"id": proxima["id"], "hora": proxima["hora"].strftime("%H:%M"),
                             "cliente_nombre": proxima.get("cliente_nombre")}
                            if proxima
                            else None
                        ),
                        "reserva_asistio": (
                            {"id": asistio["id"], "cliente_nombre": asistio.get("cliente_nombre")}
                            if asistio
                            else None
                        ),
                    }
                )
            return resultado

    def listar_cuentas(self, actor: Actor, estado: str | None = None) -> list[dict]:
        """RF-MES-12: el Mozo ve las suyas; el Administrador, las de su sede."""
        exigir_personal_de_sala(actor)
        if estado not in (None, "ABIERTA", "CERRADA"):
            raise ErrorAtencionMesa("Estado de cuenta inválido.", 400, campo="estado")
        mozo_id = actor.id if actor.rol == "MOZO" else None
        with self._uow_factory() as uow:
            cuentas = uow.cuentas.listar(actor.sede_id, estado, mozo_id)
            return [self._json_cuenta(c, uow.pedidos.de_cuenta(c["id"])) for c in cuentas]

    def obtener_cuenta(self, actor: Actor, cuenta_id: int) -> dict:
        exigir_personal_de_sala(actor)
        with self._uow_factory() as uow:
            cuenta = uow.cuentas.obtener(cuenta_id)
            if cuenta is None:
                raise ErrorAtencionMesa("Cuenta no encontrada.", 404)
            exigir_misma_sede(actor, cuenta["sede_id"])
            if actor.rol == "MOZO":
                exigir_dueno_de_la_cuenta(actor, cuenta["mozo_id"])
            return self._json_cuenta(cuenta, uow.pedidos.de_cuenta(cuenta_id))

    # ------------------------------------------------------------ abrir cuenta
    def abrir_cuenta(
        self,
        actor: Actor,
        mesa_id: int,
        reserva_id: int | None = None,
        confirmar_aviso_reserva: bool = False,
    ) -> dict:
        """RF-MES-02, RN-17, RN-21, ESC-22."""
        exigir_mozo(actor)
        ahora = self._ahora()
        aviso_confirmado: dict | None = None
        try:
            with self._uow_factory() as uow:
                # Serializa a los mozos que abren la misma mesa: el segundo espera
                # aquí y encuentra la cuenta ya creada.
                mesa = uow.mesas.obtener(mesa_id, bloquear=True)
                if mesa is None:
                    raise ErrorAtencionMesa("Mesa no encontrada.", 404)
                exigir_misma_sede(actor, mesa["sede_id"])
                if not mesa["activo"]:
                    raise ErrorAtencionMesa("La mesa no está disponible.", 409)
                existente = uow.cuentas.abierta_de_mesa(mesa_id)
                if existente is not None:
                    raise self._mesa_con_cuenta(existente)

                duracion = self._duracion_min(uow)
                reservas = uow.reservas.vigentes_de_mesa(mesa_id, ahora.date())
                if reserva_id is not None:
                    reserva = uow.reservas.obtener(reserva_id)
                    if (
                        reserva is None
                        or reserva["sede_id"] != actor.sede_id
                        or reserva["mesa_id"] != mesa_id
                    ):
                        raise ErrorAtencionMesa("Reserva no encontrada.", 404, campo="reserva_id")
                    if reserva["estado"] != "asistio":
                        raise ErrorAtencionMesa(
                            "La reserva debe estar marcada como Asistió.", 422, campo="reserva_id"
                        )
                    if uow.cuentas.de_reserva(reserva_id) is not None:
                        raise ErrorAtencionMesa(
                            "Esa reserva ya tiene una cuenta.", 409, campo="reserva_id"
                        )
                else:
                    pendiente = self._asistio_vigente(uow, reservas, ahora, duracion)
                    if pendiente is not None:
                        raise ErrorAtencionMesa(
                            "La mesa tiene una reserva que ya llegó; abra la cuenta desde esa reserva.",
                            409,
                            codigo=RESERVA_PENDIENTE,
                            datos={"reserva": {"id": pendiente["id"],
                                               "cliente_nombre": pendiente.get("cliente_nombre")}},
                        )
                    proxima = next(
                        (r for r in reservas if reserva_en_ventana(r, ahora, VENTANA_AVISO_RESERVA_MIN)),
                        None,
                    )
                    if proxima is not None:
                        info = {"id": proxima["id"], "hora": proxima["hora"].strftime("%H:%M")}
                        if not confirmar_aviso_reserva:
                            raise ErrorAtencionMesa(
                                f"La mesa tiene una reserva a las {formatear_hora_12h(proxima['hora'])}. "
                                "Confirme que el cliente terminará a tiempo para continuar.",
                                409,
                                campo="confirmar_aviso_reserva",
                                codigo=AVISO_RESERVA,
                                datos={"requiere_confirmacion": True, "reserva": info},
                            )
                        aviso_confirmado = info

                cuenta = uow.cuentas.crear(actor.sede_id, mesa_id, actor.id, reserva_id, ahora)
                uow.mesas.cambiar_estado(mesa_id, "OCUPADA")
                uow.events.add(evento_cuenta_abierta(cuenta))
                uow.events.add(evento_mesa_estado(actor.sede_id, mesa_id, mesa["numero"], "OCUPADA"))
                uow.commit()
        except ErrorAtencionMesa as error:
            if error.codigo == MESA_CON_CUENTA and "cuenta" not in error.datos:
                # Perdió la carrera contra el índice único: informa la cuenta ganadora.
                with self._uow_factory() as consulta:
                    ganadora = consulta.cuentas.abierta_de_mesa(mesa_id)
                    if ganadora is not None:
                        raise self._mesa_con_cuenta(ganadora) from error
            raise
        despues = {"mesa_id": mesa_id, "reserva_id": reserva_id}
        if aviso_confirmado:
            despues["aviso_reserva_confirmado"] = aviso_confirmado
        self._auditar(actor.id, actor.sede_id, "CREAR", "cuentas", cuenta["id"], None, despues)
        return self._json_cuenta(cuenta, [])

    def _mesa_con_cuenta(self, cuenta: dict) -> ErrorAtencionMesa:
        return ErrorAtencionMesa(
            "La mesa ya tiene una cuenta abierta.",
            409,
            codigo=MESA_CON_CUENTA,
            datos={"cuenta": self._json_cuenta(cuenta)},
        )

    # ----------------------------------------------------------------- pedidos
    def tomar_pedido(
        self, actor: Actor, cuenta_id: int, items: list[dict], notas: str | None = None
    ) -> dict:
        """RF-MES-03/04: pedido anónimo en mesa, sin pago previo."""
        exigir_mozo(actor)
        ahora = self._ahora()
        with self._uow_factory() as uow:
            cuenta = self._cuenta_operable(uow, actor, cuenta_id)
            pedido = uow.pedidos.crear_en_mesa(cuenta, items, notas, ahora)
            total = total_de_cuenta(uow.pedidos.de_cuenta(cuenta_id))
            uow.cuentas.guardar_total(cuenta_id, total)
            uow.events.add(self._aviso_cuenta(cuenta["sede_id"], cuenta_id))
            uow.commit()
        return {**self._json_pedido(pedido), "cuenta_id": cuenta_id, "total_cuenta": _numero(total)}

    def enviar_a_cocina(self, actor: Actor, pedido_id: int) -> dict:
        """RF-MES-05, RN-19: descuenta el stock en la misma UoW que lo envía."""
        exigir_mozo(actor)
        ahora = self._ahora()
        with self._uow_factory() as uow:
            pedido = self._pedido_operable(uow, actor, pedido_id)
            cuenta = uow.cuentas.obtener(pedido["cuenta_id"], bloquear=True)
            if cuenta["estado"] != "ABIERTA":
                raise ErrorAtencionMesa("La cuenta ya está cerrada.", 409)
            if pedido["estado"] != "RECIBIDO" or pedido.get("enviado_cocina_at") is not None:
                raise ErrorAtencionMesa("El pedido ya fue enviado a cocina.", 409)
            descuento = uow.inventario.descontar(pedido_id)
            if descuento.get("sin_stock"):
                uow.rollback()
                raise ErrorAtencionMesa(
                    "Stock insuficiente para enviar el pedido a cocina.",
                    409,
                    campo="stock",
                    datos={"faltantes": descuento.get("faltantes", [])},
                )
            uow.pedidos.marcar_enviado(pedido_id, ahora, actor.id)
            uow.events.add(
                DomainEvent(
                    "pedido_enviado_cocina",
                    {
                        "pedido_id": pedido["id"],
                        "codigo": pedido["codigo"],
                        "sede_id": pedido["sede_id"],
                        "estado": "RECIBIDO",
                        "estado_pago": pedido["estado_pago"],
                    },
                )
            )
            for insumo in descuento.get("stock_bajo", []):
                uow.events.add(
                    DomainEvent(
                        "inventario_stock_bajo",
                        {
                            "sede_id": pedido["sede_id"],
                            "insumo_id": insumo["id"],
                            "nombre": insumo["nombre"],
                            "stock_actual": insumo["stock_actual"],
                            "stock_minimo": insumo["stock_minimo"],
                        },
                    )
                )
            uow.events.add(self._aviso_cuenta(pedido["sede_id"], pedido["cuenta_id"]))
            uow.commit()
        return {"id": pedido_id, "estado": "RECIBIDO", "enviado_cocina_at": _iso(ahora)}

    def cancelar_pedido(self, actor: Actor, pedido_id: int) -> dict:
        """RF-MES-11, RN-05: solo en Recibido; si ya salió a cocina se revierte el stock."""
        exigir_mozo(actor)
        ahora = self._ahora()
        with self._uow_factory() as uow:
            pedido = self._pedido_operable(uow, actor, pedido_id)
            cuenta = uow.cuentas.obtener(pedido["cuenta_id"], bloquear=True)
            if cuenta["estado"] != "ABIERTA":
                raise ErrorAtencionMesa("La cuenta ya está cerrada.", 409)
            if not puede_cancelar_pedido(pedido["estado"]):
                raise ErrorAtencionMesa(
                    "Solo se puede cancelar un pedido en estado 'RECIBIDO'.", 422
                )
            if pedido.get("enviado_cocina_at") is not None:
                uow.inventario.revertir(pedido_id, actor.id)
            uow.pedidos.marcar_cancelado(
                pedido_id, "Cancelado por el mozo", actor.id, ahora
            )
            total = total_de_cuenta(uow.pedidos.de_cuenta(pedido["cuenta_id"]))
            uow.cuentas.guardar_total(pedido["cuenta_id"], total)
            uow.events.add(
                DomainEvent(
                    "pedido_estado_cambiado",
                    {
                        "pedido_id": pedido["id"],
                        "codigo": pedido["codigo"],
                        "sede_id": pedido["sede_id"],
                        "estado": "CANCELADO",
                        "estado_pago": pedido["estado_pago"],
                        "estado_anterior": "RECIBIDO",
                    },
                )
            )
            uow.events.add(self._aviso_cuenta(pedido["sede_id"], pedido["cuenta_id"]))
            uow.commit()
        return {"id": pedido_id, "estado": "CANCELADO", "total_cuenta": _numero(total)}

    # ------------------------------------------------------------------ cierre
    def cerrar_cuenta(self, actor: Actor, cuenta_id: int, metodo: str | None) -> dict:
        """RF-MES-07, RF-PAG-07, RN-18: un pago presencial por pedido entregado."""
        exigir_mozo(actor)
        metodo = validar_metodo_de_cobro(metodo)
        ahora = self._ahora()
        with self._uow_factory() as uow:
            cuenta = self._cuenta_operable(uow, actor, cuenta_id)
            pedidos = uow.pedidos.de_cuenta(cuenta_id)
            pendientes = pedidos_que_impiden_cerrar(pedidos)
            if pendientes:
                raise ErrorAtencionMesa(
                    "No se puede cerrar la cuenta: hay pedidos sin entregar. "
                    "Entréguelos o cancélelos primero.",
                    409,
                    datos={"pedidos_pendientes": [p["codigo"] for p in pendientes]},
                )
            total = total_de_cuenta(pedidos)
            cobrados = [p for p in pedidos if p["estado"] == "ENTREGADO"]
            for pedido in cobrados:
                uow.pagos.registrar_cobro_presencial(
                    pedido["id"], cuenta_id, Decimal(str(pedido["total"])), metodo, ahora
                )
                uow.pedidos.marcar_pagado(pedido["id"], ahora)
            uow.cuentas.cerrar(cuenta_id, total, ahora)
            if cuenta.get("reserva_id"):
                uow.reservas.completar(cuenta["reserva_id"])
            mesa = uow.mesas.obtener(cuenta["mesa_id"], bloquear=True)
            self._sincronizar_mesa(uow, mesa, ahora)
            uow.events.add(
                evento_cuenta_cerrada(cuenta, [p["id"] for p in cobrados], metodo, total)
            )
            uow.events.add(self._aviso_cuenta(cuenta["sede_id"], cuenta_id))
            uow.commit()
        self._auditar(
            actor.id, actor.sede_id, "EDITAR", "cuentas", cuenta_id,
            {"estado": "ABIERTA"},
            {"estado": "CERRADA", "metodo": metodo, "total": str(total)},
        )
        return {
            "id": cuenta_id,
            "estado": "CERRADA",
            "total": _numero(total),
            "metodo": metodo,
            "cerrada_at": _iso(ahora),
            # Un comprobante por pedido cobrado (GET /api/pedidos/{id}/comprobante[.pdf], RF-PAG-05/07).
            "pedidos_cobrados": [{"id": p["id"], "codigo": p["codigo"]} for p in cobrados],
        }

    # ------------------------------------------------------------- liberación
    def liberar_mesa(self, actor: Actor, mesa_id: int) -> dict:
        """RF-MES-10, RN-20: libera una mesa Ocupada sin cuenta abierta."""
        exigir_personal_de_sala(actor)
        ahora = self._ahora()
        with self._uow_factory() as uow:
            mesa = uow.mesas.obtener(mesa_id, bloquear=True)
            if mesa is None:
                raise ErrorAtencionMesa("Mesa no encontrada.", 404)
            exigir_misma_sede(actor, mesa["sede_id"])
            if uow.cuentas.abierta_de_mesa(mesa_id) is not None:
                raise ErrorAtencionMesa(
                    "La mesa tiene una cuenta abierta; ciérrela antes de liberarla.", 409,
                    codigo=MESA_CON_CUENTA,
                )
            if mesa["estado"] != "OCUPADA":
                raise ErrorAtencionMesa("La mesa no está ocupada.", 409)
            for reserva in uow.reservas.vigentes_de_mesa(mesa_id, ahora.date()):
                if reserva["estado"] == "asistio" and uow.cuentas.de_reserva(reserva["id"]) is None:
                    uow.reservas.completar(reserva["id"])
            estado = self._sincronizar_mesa(uow, mesa, ahora)
            uow.commit()
        self._auditar(
            actor.id, actor.sede_id, "EDITAR", "mesa", mesa_id,
            {"estado": "OCUPADA"}, {"estado": estado},
        )
        return {"id": mesa_id, "estado": estado}

    def reconciliar_mesas(self) -> int:
        """RN-20, tarea de 1 min: alinea mesas con cuentas y reservas, y libera las vencidas."""
        ahora = self._ahora()
        cambios = 0
        with self._uow_factory() as uow:
            duracion = self._duracion_min(uow)
            for reserva in uow.reservas.vigentes_de_hoy(ahora.date()):
                if (
                    reserva["estado"] == "asistio"
                    and fin_de_reserva(reserva["fecha"], reserva["hora"], duracion) <= ahora
                    and uow.cuentas.de_reserva(reserva["id"]) is None
                ):
                    uow.reservas.completar(reserva["id"])
            for mesa_id in uow.mesas.ids_activas():
                mesa = uow.mesas.obtener(mesa_id, bloquear=True)
                if mesa is None:
                    continue
                anterior = mesa["estado"]
                if self._sincronizar_mesa(uow, mesa, ahora) != anterior:
                    cambios += 1
            uow.commit()
        return cambios
