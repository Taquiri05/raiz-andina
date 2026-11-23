"""Casos de uso de Atención en mesa con fakes: sin Flask, base de datos ni Redis."""
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.core.application import AfterCommitEvents
from app.modules.atencion_mesa.application.service import ServicioAtencionMesa
from app.modules.atencion_mesa.domain.reglas import (
    Actor,
    ErrorAtencionMesa,
    estado_mesa_esperado,
    pedidos_que_impiden_cerrar,
    puede_cancelar_pedido,
    reserva_en_ventana,
    total_de_cuenta,
)

LIMA = ZoneInfo("America/Lima")
AHORA = datetime(2026, 11, 6, 13, 0, tzinfo=LIMA)
HOY = date(2026, 11, 6)
MOZO = Actor(id=7, rol="MOZO", sede_id=1)


class Reloj:
    def now(self):
        return AHORA


class Mesas:
    def __init__(self, datos):
        self.datos = datos
        self.bloqueos = []

    def listar(self, sede_id):
        return [m.copy() for m in self.datos.values() if m["sede_id"] == sede_id]

    def obtener(self, mesa_id, *, bloquear=False):
        if bloquear:
            self.bloqueos.append(mesa_id)
        mesa = self.datos.get(mesa_id)
        return mesa.copy() if mesa else None

    def cambiar_estado(self, mesa_id, estado):
        self.datos[mesa_id]["estado"] = estado

    def ids_activas(self):
        return [i for i, m in self.datos.items() if m["activo"]]


class Cuentas:
    def __init__(self):
        self.filas = []
        self.fallar_al_crear = False

    def abierta_de_mesa(self, mesa_id):
        return next((c.copy() for c in self.filas if c["mesa_id"] == mesa_id and c["estado"] == "ABIERTA"), None)

    def de_reserva(self, reserva_id):
        return next((c.copy() for c in self.filas if c["reserva_id"] == reserva_id), None)

    def crear(self, sede_id, mesa_id, mozo_id, reserva_id, ahora):
        if self.fallar_al_crear:
            raise ErrorAtencionMesa("x", 409, codigo="mesa_con_cuenta_abierta")
        cuenta = {"id": len(self.filas) + 1, "sede_id": sede_id, "mesa_id": mesa_id, "mesa_numero": 5,
                  "mozo_id": mozo_id, "reserva_id": reserva_id, "estado": "ABIERTA",
                  "total": Decimal("0"), "abierta_at": ahora, "cerrada_at": None}
        self.filas.append(cuenta)
        return cuenta.copy()

    def obtener(self, cuenta_id, *, bloquear=False):
        return next((c.copy() for c in self.filas if c["id"] == cuenta_id), None)

    def listar(self, sede_id, estado, mozo_id):
        return [c.copy() for c in self.filas if c["sede_id"] == sede_id
                and (estado is None or c["estado"] == estado) and (mozo_id is None or c["mozo_id"] == mozo_id)]

    def guardar_total(self, cuenta_id, total):
        next(c for c in self.filas if c["id"] == cuenta_id)["total"] = total

    def cerrar(self, cuenta_id, total, ahora):
        cuenta = next(c for c in self.filas if c["id"] == cuenta_id)
        cuenta.update(estado="CERRADA", total=total, cerrada_at=ahora)

    def mesas_con_cuenta_abierta(self):
        return {c["mesa_id"] for c in self.filas if c["estado"] == "ABIERTA"}


class Reservas:
    def __init__(self, filas=()):
        self.filas = [dict(r) for r in filas]

    def vigentes_de_mesa(self, mesa_id, hoy):
        return [r.copy() for r in self.filas if r["mesa_id"] == mesa_id and r["estado"] in ("confirmada", "asistio")]

    def vigentes_de_hoy(self, hoy):
        return [r.copy() for r in self.filas if r["estado"] in ("confirmada", "asistio")]

    def obtener(self, reserva_id):
        return next((r.copy() for r in self.filas if r["id"] == reserva_id), None)

    def completar(self, reserva_id):
        next(r for r in self.filas if r["id"] == reserva_id)["estado"] = "completada"


class Pedidos:
    def __init__(self):
        self.filas = []
        self.enviados = []

    def crear_en_mesa(self, cuenta, items, notas, ahora):
        pedido = {"id": len(self.filas) + 1, "codigo": f"RA-{len(self.filas) + 1}", "sede_id": cuenta["sede_id"],
                  "cuenta_id": cuenta["id"], "mozo_id": cuenta["mozo_id"], "estado": "RECIBIDO",
                  "estado_pago": "PENDIENTE", "total": Decimal("20.00"), "enviado_cocina_at": None, "items": []}
        self.filas.append(pedido)
        return pedido.copy()

    def obtener(self, pedido_id, *, bloquear=False):
        return next((p.copy() for p in self.filas if p["id"] == pedido_id), None)

    def de_cuenta(self, cuenta_id):
        return [p.copy() for p in self.filas if p["cuenta_id"] == cuenta_id]

    def marcar_enviado(self, pedido_id, ahora, actor_id):
        next(p for p in self.filas if p["id"] == pedido_id)["enviado_cocina_at"] = ahora
        self.enviados.append(pedido_id)

    def marcar_cancelado(self, pedido_id, motivo, actor_id, ahora):
        next(p for p in self.filas if p["id"] == pedido_id)["estado"] = "CANCELADO"

    def marcar_pagado(self, pedido_id, ahora):
        next(p for p in self.filas if p["id"] == pedido_id)["estado_pago"] = "CONFIRMADO"


class Inventario:
    def __init__(self):
        self.sin_stock = False
        self.descontados, self.revertidos = [], []

    def descontar(self, pedido_id):
        if self.sin_stock:
            return {"sin_stock": True, "faltantes": [{"nombre": "Pollo"}]}
        self.descontados.append(pedido_id)
        return {"aplicado": True, "stock_bajo": []}

    def revertir(self, pedido_id, actor_id):
        self.revertidos.append(pedido_id)


class Pagos:
    def __init__(self):
        self.cobros = []

    def registrar_cobro_presencial(self, pedido_id, cuenta_id, monto, metodo, ahora):
        self.cobros.append((pedido_id, cuenta_id, monto, metodo))
        return len(self.cobros)


class Parametros:
    def obtener(self, clave, defecto):
        return defecto


class Mundo:
    """Estado compartido entre unidades de trabajo, con publicación posterior al commit."""

    def __init__(self, reservas=()):
        self.mesas = Mesas({5: {"id": 5, "sede_id": 1, "numero": 5, "capacidad": 4, "activo": True, "estado": "LIBRE"}})
        self.cuentas, self.reservas, self.pedidos = Cuentas(), Reservas(reservas), Pedidos()
        self.inventario, self.pagos = Inventario(), Pagos()
        self.publicados, self.auditoria, self.commits, self.rollbacks = [], [], 0, 0

    def uow(self):
        mundo = self

        class Uow:
            mesas, cuentas, reservas = mundo.mesas, mundo.cuentas, mundo.reservas
            pedidos, inventario, pagos, parametros = mundo.pedidos, mundo.inventario, mundo.pagos, Parametros()

            def __init__(self):
                self.events = AfterCommitEvents()

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def commit(self):
                mundo.commits += 1
                mundo.publicados.extend(e.nombre for e in self.events.drain())

            def rollback(self):
                mundo.rollbacks += 1
                self.events.discard()

        return Uow()

    def servicio(self):
        return ServicioAtencionMesa(self.uow, Reloj(), lambda *a, **k: self.auditoria.append(a))


def reserva(id=1, estado="confirmada", hora=time(13, 30)):
    return {"id": id, "sede_id": 1, "mesa_id": 5, "fecha": HOY, "hora": hora, "estado": estado,
            "cliente_nombre": "Ana", "num_personas": 2}


# ----------------------------------------------------------------- dominio
def test_estado_de_la_mesa_sale_de_cuentas_y_reservas():
    assert estado_mesa_esperado(cuenta_abierta=True, reserva_asistio_vigente=False, reserva_proxima=True) == "OCUPADA"
    assert estado_mesa_esperado(cuenta_abierta=False, reserva_asistio_vigente=True, reserva_proxima=False) == "OCUPADA"
    assert estado_mesa_esperado(cuenta_abierta=False, reserva_asistio_vigente=False, reserva_proxima=True) == "RESERVADA"
    assert estado_mesa_esperado(cuenta_abierta=False, reserva_asistio_vigente=False, reserva_proxima=False) == "LIBRE"


def test_ventana_de_90_minutos_para_el_aviso():
    ahora = datetime(2026, 11, 6, 13, 0)
    assert reserva_en_ventana(reserva(hora=time(14, 30)), ahora, 90)
    assert not reserva_en_ventana(reserva(hora=time(14, 31)), ahora, 90)
    assert reserva_en_ventana(reserva(hora=time(12, 50)), ahora, 90)  # confirmada y ya debía llegar
    assert not reserva_en_ventana(reserva(estado="asistio", hora=time(13, 30)), ahora, 90)


def test_total_cierre_y_cancelacion_en_dominio():
    pedidos = [{"estado": "ENTREGADO", "total": "10.50"}, {"estado": "CANCELADO", "total": "99"}]
    assert total_de_cuenta(pedidos) == Decimal("10.50")
    assert pedidos_que_impiden_cerrar([{"estado": "LISTO"}, {"estado": "ENTREGADO"}]) == [{"estado": "LISTO"}]
    assert puede_cancelar_pedido("RECIBIDO") and not puede_cancelar_pedido("EN_PREPARACION")


# ----------------------------------------------------------- abrir cuenta
def test_abrir_cuenta_bloquea_la_fila_de_la_mesa_y_publica_despues_del_commit():
    mundo = Mundo()
    cuenta = mundo.servicio().abrir_cuenta(MOZO, 5)
    assert mundo.mesas.bloqueos == [5]
    assert mundo.mesas.datos[5]["estado"] == "OCUPADA"
    assert mundo.publicados == ["cuenta_abierta", "mesa_estado_cambiado"]
    assert cuenta["estado"] == "ABIERTA" and mundo.auditoria[0][2] == "CREAR"


def test_la_segunda_apertura_recibe_409_con_la_cuenta_existente_y_no_publica():
    mundo = Mundo()
    servicio = mundo.servicio()
    primera = servicio.abrir_cuenta(MOZO, 5)
    publicados = list(mundo.publicados)
    with pytest.raises(ErrorAtencionMesa) as error:
        servicio.abrir_cuenta(Actor(8, "MOZO", 1), 5)
    assert error.value.status_code == 409 and error.value.datos["cuenta"]["id"] == primera["id"]
    assert mundo.publicados == publicados


def test_perder_la_carrera_contra_el_indice_devuelve_la_cuenta_ganadora():
    mundo = Mundo()
    mundo.servicio().abrir_cuenta(MOZO, 5)
    mundo.cuentas.abierta_de_mesa_original = mundo.cuentas.abierta_de_mesa
    llamadas = {"n": 0}

    def ciego_la_primera_vez(mesa_id):
        llamadas["n"] += 1
        return None if llamadas["n"] == 1 else mundo.cuentas.abierta_de_mesa_original(mesa_id)

    mundo.cuentas.abierta_de_mesa = ciego_la_primera_vez
    mundo.cuentas.fallar_al_crear = True
    with pytest.raises(ErrorAtencionMesa) as error:
        mundo.servicio().abrir_cuenta(Actor(8, "MOZO", 1), 5)
    assert error.value.status_code == 409 and error.value.datos["cuenta"]["id"] == 1


def test_reserva_proxima_avisa_y_exige_confirmacion_pero_no_bloquea():
    mundo = Mundo([reserva(hora=time(14, 0))])
    with pytest.raises(ErrorAtencionMesa) as error:
        mundo.servicio().abrir_cuenta(MOZO, 5)
    assert error.value.codigo == "aviso_reserva_proxima" and error.value.datos["reserva"]["hora"] == "14:00"
    cuenta = mundo.servicio().abrir_cuenta(MOZO, 5, confirmar_aviso_reserva=True)
    assert cuenta["estado"] == "ABIERTA"
    assert mundo.auditoria[0][6]["aviso_reserva_confirmado"]["hora"] == "14:00"


def test_reserva_que_ya_llego_bloquea_salvo_que_se_abra_desde_ella():
    mundo = Mundo([reserva(estado="asistio", hora=time(12, 45))])
    with pytest.raises(ErrorAtencionMesa) as error:
        mundo.servicio().abrir_cuenta(MOZO, 5)
    assert error.value.codigo == "reserva_asistio_pendiente"
    cuenta = mundo.servicio().abrir_cuenta(MOZO, 5, reserva_id=1)
    assert cuenta["reserva_id"] == 1


def test_abrir_desde_una_reserva_exige_que_haya_asistido():
    mundo = Mundo([reserva(estado="confirmada", hora=time(18, 0))])
    with pytest.raises(ErrorAtencionMesa) as error:
        mundo.servicio().abrir_cuenta(MOZO, 5, reserva_id=1)
    assert error.value.status_code == 422


def test_solo_un_mozo_de_la_sede_de_la_mesa_puede_abrir():
    mundo = Mundo()
    for actor, codigo in ((Actor(1, "ADMIN_SEDE", 1), 403), (Actor(7, "MOZO", 2), 404), (Actor(7, "MOZO", None), 403)):
        with pytest.raises(ErrorAtencionMesa) as error:
            mundo.servicio().abrir_cuenta(actor, 5)
        assert error.value.status_code == codigo


# ------------------------------------------------------- enviar y cancelar
def _con_pedido(mundo):
    servicio = mundo.servicio()
    cuenta = servicio.abrir_cuenta(MOZO, 5)
    pedido = servicio.tomar_pedido(MOZO, cuenta["id"], [{"producto_id": 1, "cantidad": 1}])
    return servicio, cuenta, pedido


def test_enviar_descuenta_stock_en_la_misma_uow_y_publica_una_vez():
    mundo = Mundo()
    servicio, _, pedido = _con_pedido(mundo)
    commits = mundo.commits
    servicio.enviar_a_cocina(MOZO, pedido["id"])
    assert mundo.inventario.descontados == [pedido["id"]] and mundo.pedidos.enviados == [pedido["id"]]
    assert mundo.commits == commits + 1  # un único commit para stock y envío
    assert "pedido_enviado_cocina" in mundo.publicados


def test_sin_stock_revierte_todo_y_no_publica():
    mundo = Mundo()
    servicio, _, pedido = _con_pedido(mundo)
    mundo.inventario.sin_stock = True
    publicados = list(mundo.publicados)
    with pytest.raises(ErrorAtencionMesa) as error:
        servicio.enviar_a_cocina(MOZO, pedido["id"])
    assert error.value.status_code == 409 and mundo.rollbacks == 1
    assert mundo.pedidos.enviados == [] and mundo.publicados == publicados


def test_cancelar_enviado_revierte_stock_y_recalcula_el_total():
    mundo = Mundo()
    servicio, cuenta, pedido = _con_pedido(mundo)
    servicio.enviar_a_cocina(MOZO, pedido["id"])
    resultado = servicio.cancelar_pedido(MOZO, pedido["id"])
    assert mundo.inventario.revertidos == [pedido["id"]] and resultado["total_cuenta"] == 0


def test_cancelar_sin_enviar_no_toca_el_stock():
    mundo = Mundo()
    servicio, _, pedido = _con_pedido(mundo)
    servicio.cancelar_pedido(MOZO, pedido["id"])
    assert mundo.inventario.revertidos == []


# ------------------------------------------------------------------ cierre
def test_cierre_cobra_un_pago_por_pedido_entregado_y_publica_cuenta_cerrada():
    mundo = Mundo()
    servicio, cuenta, pedido = _con_pedido(mundo)
    mundo.pedidos.filas[0]["estado"] = "ENTREGADO"
    resultado = servicio.cerrar_cuenta(MOZO, cuenta["id"], "EFECTIVO")
    assert mundo.pagos.cobros == [(pedido["id"], cuenta["id"], Decimal("20.00"), "EFECTIVO")]
    assert resultado["total"] == 20.0 and mundo.mesas.datos[5]["estado"] == "LIBRE"
    assert "cuenta_cerrada" in mundo.publicados and mundo.auditoria[-1][3:5] == ("cuentas", cuenta["id"])


def test_cierre_con_pedidos_sin_entregar_no_cobra_nada():
    mundo = Mundo()
    servicio, cuenta, _ = _con_pedido(mundo)
    with pytest.raises(ErrorAtencionMesa) as error:
        servicio.cerrar_cuenta(MOZO, cuenta["id"], "EFECTIVO")
    assert error.value.status_code == 409 and mundo.pagos.cobros == []


def test_cierre_completa_la_reserva_de_origen():
    mundo = Mundo([reserva(estado="asistio", hora=time(12, 45))])
    servicio = mundo.servicio()
    cuenta = servicio.abrir_cuenta(MOZO, 5, reserva_id=1)
    servicio.cerrar_cuenta(MOZO, cuenta["id"], "TARJETA")
    assert mundo.reservas.filas[0]["estado"] == "completada"


# ----------------------------------------------------------- reconciliación
def test_mesa_ocupada_por_reserva_asistio_se_libera_pasada_la_hora_de_fin():
    mundo = Mundo([reserva(estado="asistio", hora=time(11, 0))])  # fin 12:30 < 13:00
    mundo.mesas.datos[5]["estado"] = "OCUPADA"
    assert mundo.servicio().reconciliar_mesas() == 1
    assert mundo.mesas.datos[5]["estado"] == "LIBRE" and mundo.reservas.filas[0]["estado"] == "completada"
    assert mundo.publicados == ["mesa_estado_cambiado"]


def test_mesa_con_cuenta_abierta_nunca_se_libera_por_la_tarea():
    mundo = Mundo()
    mundo.servicio().abrir_cuenta(MOZO, 5)
    assert mundo.servicio().reconciliar_mesas() == 0
    assert mundo.mesas.datos[5]["estado"] == "OCUPADA"


def test_la_tarea_marca_reservada_una_mesa_con_reserva_proxima_y_la_libera_despues():
    mundo = Mundo([reserva(hora=time(14, 0))])
    mundo.servicio().reconciliar_mesas()
    assert mundo.mesas.datos[5]["estado"] == "RESERVADA"
    mundo.reservas.filas[0]["estado"] = "cancelada"
    mundo.servicio().reconciliar_mesas()
    assert mundo.mesas.datos[5]["estado"] == "LIBRE"


def test_liberar_manual_rechaza_si_hay_cuenta_y_libera_la_reserva_que_no_abrio_cuenta():
    mundo = Mundo()
    mundo.servicio().abrir_cuenta(MOZO, 5)
    with pytest.raises(ErrorAtencionMesa) as error:
        mundo.servicio().liberar_mesa(MOZO, 5)
    assert error.value.status_code == 409

    otro = Mundo([reserva(estado="asistio", hora=time(12, 45))])
    otro.mesas.datos[5]["estado"] = "OCUPADA"
    assert otro.servicio().liberar_mesa(MOZO, 5) == {"id": 5, "estado": "LIBRE"}
    assert otro.reservas.filas[0]["estado"] == "completada"
