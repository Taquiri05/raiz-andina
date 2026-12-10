"""Fidelización con fakes: reglas de puntos, niveles, canje, cupones e idempotencia."""
from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.core.application import AfterCommitEvents
from app.modules.fidelizacion.application.service import (
    ReservarCupon,
    ServicioFidelizacion,
    validar_item_catalogo,
)
from app.modules.fidelizacion.domain.reglas import (
    Configuracion,
    ErrorFidelizacion,
    calcular_descuento,
    nivel_para,
    progreso_de_nivel,
    puntos_a_acreditar,
)

LIMA = ZoneInfo("America/Lima")
AHORA = datetime(2026, 11, 6, 13, 0, tzinfo=LIMA)
AHORA_COL = datetime(2026, 11, 6, 13, 0)
CFG = Configuracion()


class Reloj:
    def now(self):
        return AHORA


class Cuentas:
    def __init__(self):
        self.filas = {}

    def obtener_o_crear(self, usuario_id, ahora):
        return self.filas.setdefault(
            usuario_id, {"usuario_id": usuario_id, "saldo_puntos": 0, "puntos_12_meses": 0,
                         "nivel": "BRONCE", "nivel_actualizado_at": None}
        ).copy()

    def lectura(self, usuario_id):
        fila = self.filas.get(usuario_id)
        return fila.copy() if fila else None

    def guardar(self, usuario_id, saldo, puntos, nivel, cambio):
        self.filas[usuario_id].update(saldo_puntos=saldo, puntos_12_meses=puntos, nivel=nivel)

    def ids(self):
        return list(self.filas)


class Movimientos:
    def __init__(self):
        self.filas = []

    def registrar_si_nuevo(self, usuario_id, tipo, puntos, ahora, *, pedido_id=None, cupon_id=None, descripcion=None):
        if pedido_id is not None and any(m["pedido_id"] == pedido_id and m["tipo"] == tipo for m in self.filas):
            return False
        self.filas.append({"id": len(self.filas) + 1, "usuario_id": usuario_id, "tipo": tipo, "puntos": puntos,
                           "pedido_id": pedido_id, "cupon_id": cupon_id, "created_at": ahora})
        return True

    def obtener_de_pedido(self, pedido_id, tipo):
        return next((m for m in self.filas if m["pedido_id"] == pedido_id and m["tipo"] == tipo), None)

    def listar(self, usuario_id, pagina, por_pagina):
        items = [m for m in self.filas if m["usuario_id"] == usuario_id]
        return {"items": items, "total": len(items), "pagina": pagina, "por_pagina": por_pagina}

    def puntos_netos_desde(self, usuario_id, desde):
        return sum(m["puntos"] for m in self.filas if m["usuario_id"] == usuario_id
                   and m["tipo"] in ("GANADO", "REVERTIDO") and m["created_at"] >= desde)


class Catalogo:
    def __init__(self, items):
        self.items = {i["id"]: dict(i) for i in items}

    def listar(self, solo_activos):
        return [i.copy() for i in self.items.values() if i["activo"] or not solo_activos]

    def obtener(self, catalogo_id):
        item = self.items.get(catalogo_id)
        return item.copy() if item else None

    def crear(self, datos):
        nuevo = {"id": len(self.items) + 1, **datos}
        self.items[nuevo["id"]] = nuevo
        return nuevo.copy()

    def actualizar(self, catalogo_id, datos):
        self.items[catalogo_id].update(datos)
        return self.items[catalogo_id].copy()


class Cupones:
    def __init__(self):
        self.filas = {}
        self.fallar_uso = False

    def existe_codigo(self, codigo):
        return any(c["codigo"] == codigo for c in self.filas.values())

    def crear(self, usuario_id, catalogo_id, codigo, vence_at, ahora):
        cupon = {"id": len(self.filas) + 1, "usuario_id": usuario_id, "catalogo_id": catalogo_id,
                 "codigo": codigo, "estado": "DISPONIBLE", "vence_at": vence_at,
                 "tipo_descuento": "MONTO", "valor": Decimal("10"), "monto_minimo_pedido": Decimal("0")}
        self.filas[cupon["id"]] = cupon
        return cupon.copy()

    def por_codigo(self, codigo):
        return next((c.copy() for c in self.filas.values() if c["codigo"] == codigo), None)

    def por_id(self, cupon_id):
        fila = self.filas.get(cupon_id)
        return fila.copy() if fila else None

    def listar(self, usuario_id, estado):
        return [c.copy() for c in self.filas.values() if c["usuario_id"] == usuario_id]

    def marcar_usado(self, cupon_id):
        if self.fallar_uso or self.filas[cupon_id]["estado"] != "DISPONIBLE":
            return False
        self.filas[cupon_id]["estado"] = "USADO"
        return True

    def cambiar_estado(self, cupon_id, estado):
        self.filas[cupon_id]["estado"] = estado

    def vencer_los_expirados(self, ahora):
        vencidos = [c for c in self.filas.values() if c["estado"] == "DISPONIBLE" and c["vence_at"] <= ahora]
        for c in vencidos:
            c["estado"] = "VENCIDO"
        return len(vencidos)


class Pedidos:
    def __init__(self, filas=()):
        self.filas = {p["id"]: dict(p) for p in filas}
        self.liberados = []

    def obtener_para_puntos(self, pedido_id):
        fila = self.filas.get(pedido_id)
        return fila.copy() if fila else None

    def liberar_cupon(self, pedido_id):
        self.liberados.append(pedido_id)
        self.filas[pedido_id]["cupon_id"] = None


class Parametros:
    def __init__(self, datos=None):
        self.datos = datos or {}

    def todos(self):
        return dict(self.datos)

    def guardar(self, valores):
        self.datos.update(valores)


def pedido(id=1, usuario_id=7, total="100.00", estado="ENTREGADO", modalidad="DELIVERY", pago="CONFIRMADO", cupon_id=None):
    return {"id": id, "codigo": f"RA-{id}", "usuario_id": usuario_id, "total": Decimal(total), "estado": estado,
            "estado_pago": pago, "modalidad": modalidad, "cupon_id": cupon_id,
            "rol_titular": "CLIENTE" if usuario_id is not None else None}


class Mundo:
    def __init__(self, pedidos=(), catalogo=(), parametros=None):
        self.cuentas, self.movimientos = Cuentas(), Movimientos()
        self.catalogo, self.cupones = Catalogo(catalogo), Cupones()
        self.pedidos, self.parametros = Pedidos(pedidos), Parametros(parametros)
        self.publicados, self.commits = [], 0

    def uow(self):
        mundo = self

        class Uow:
            cuentas, movimientos, catalogo = mundo.cuentas, mundo.movimientos, mundo.catalogo
            cupones, pedidos, parametros = mundo.cupones, mundo.pedidos, mundo.parametros

            def __init__(self):
                self.events = AfterCommitEvents()

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def commit(self):
                mundo.commits += 1
                mundo.publicados.extend((e.nombre, dict(e.datos)) for e in self.events.drain())

            def rollback(self):
                self.events.discard()

        return Uow()

    def servicio(self):
        return ServicioFidelizacion(self.uow, Reloj())

    def nombres(self):
        return [n for n, _ in self.publicados]


ITEM = {"id": 1, "nombre": "S/ 10", "puntos_requeridos": 100, "tipo_descuento": "MONTO", "valor": Decimal("10"),
        "monto_minimo_pedido": Decimal("0"), "vigencia_dias": 30, "nivel_minimo": "BRONCE", "activo": True}


# ------------------------------------------------------------------ dominio
def test_puntos_hacia_abajo_y_multiplicador_del_nivel():
    assert puntos_a_acreditar("99.99", "BRONCE", CFG) == 99
    assert puntos_a_acreditar("100", "PLATA", CFG) == 125
    assert puntos_a_acreditar("101", "ORO", CFG) == 151  # 151.5 -> 151
    assert puntos_a_acreditar("0.99", "BRONCE", CFG) == 0


def test_niveles_en_los_bordes_de_los_umbrales():
    assert [nivel_para(p, CFG) for p in (0, 499, 500, 1499, 1500)] == ["BRONCE", "BRONCE", "PLATA", "PLATA", "ORO"]
    assert progreso_de_nivel(480, "BRONCE", CFG)["puntos_faltantes"] == 20
    assert progreso_de_nivel(2000, "ORO", CFG)["siguiente_nivel"] is None


def test_configuracion_invalida_vuelve_a_los_valores_de_fabrica():
    cfg = Configuracion.desde_parametros({"nivel_plata_min": "900", "nivel_oro_min": "100", "puntos_por_sol": "x"})
    assert (cfg.nivel_plata_min, cfg.nivel_oro_min, cfg.puntos_por_sol) == (500, 1500, Decimal("1"))
    asignada = Configuracion.desde_parametros({"puntos_por_sol": "2", "multiplicador_oro": "2"})
    assert asignada.puntos_por_sol == Decimal("2") and asignada.multiplicador_oro == Decimal("2")


def test_descuento_nunca_supera_el_subtotal():
    assert calcular_descuento("MONTO", Decimal("50"), Decimal("30")) == Decimal("30.00")
    assert calcular_descuento("PORCENTAJE", Decimal("10"), Decimal("45.50")) == Decimal("4.55")


# ----------------------------------------------------------------- acreditar
def test_entregar_acredita_puntos_y_publica_tras_el_commit():
    mundo = Mundo([pedido(total="100.00")])
    assert mundo.servicio().acreditar_pedido_entregado(1) == {"acreditado": 100}
    assert mundo.cuentas.filas[7]["saldo_puntos"] == 100
    assert mundo.nombres() == ["puntos_acreditados"] and mundo.commits == 1


def test_un_evento_repetido_no_acredita_dos_veces():
    mundo = Mundo([pedido()])
    servicio = mundo.servicio()
    servicio.acreditar_pedido_entregado(1)
    assert servicio.acreditar_pedido_entregado(1) == {"acreditado": 0}
    assert mundo.cuentas.filas[7]["saldo_puntos"] == 100
    assert len([m for m in mundo.movimientos.filas if m["tipo"] == "GANADO"]) == 1


@pytest.mark.parametrize("cambio", [
    {"usuario_id": None},  # invitado, RN-13
    {"modalidad": "EN_MESA"},  # en mesa se acredita al cerrar la cuenta
    {"estado": "LISTO"},
    {"pago": "PENDIENTE"},
])
def test_no_acredita_invitados_mesas_ni_pedidos_no_pagados_o_no_entregados(cambio):
    mundo = Mundo([pedido(**cambio)])
    assert mundo.servicio().acreditar_pedido_entregado(1) == {"acreditado": 0}
    assert mundo.movimientos.filas == [] and mundo.publicados == []


def test_el_multiplicador_es_el_del_nivel_vigente_al_acreditar():
    mundo = Mundo([pedido(total="100")])
    mundo.cuentas.filas[7] = {"usuario_id": 7, "saldo_puntos": 600, "puntos_12_meses": 600,
                              "nivel": "PLATA", "nivel_actualizado_at": None}
    assert mundo.servicio().acreditar_pedido_entregado(1) == {"acreditado": 125}


def test_subir_de_nivel_publica_nivel_cambiado():
    mundo = Mundo([pedido(total="100")])
    mundo.cuentas.filas[7] = {"usuario_id": 7, "saldo_puntos": 450, "puntos_12_meses": 450,
                              "nivel": "BRONCE", "nivel_actualizado_at": None}
    mundo.servicio().acreditar_pedido_entregado(1)
    assert mundo.cuentas.filas[7]["nivel"] == "PLATA"
    assert ("nivel_cambiado", {"usuario_id": 7, "nivel_anterior": "BRONCE", "nivel": "PLATA", "sube": True}) in mundo.publicados


def test_cuenta_cerrada_acredita_pedidos_en_mesa_de_un_cliente_identificado():
    mundo = Mundo([pedido(id=1, usuario_id=None, modalidad="EN_MESA", total="40"),
                   pedido(id=2, usuario_id=None, modalidad="EN_MESA", total="60")])
    servicio = mundo.servicio()
    assert servicio.acreditar_cuenta_cerrada([1, 2], usuario_id=7) == {"acreditado": 100}
    assert servicio.acreditar_cuenta_cerrada([1, 2], usuario_id=7) == {"acreditado": 0}  # idempotente


def test_cuenta_cerrada_anonima_no_acredita_nada():
    mundo = Mundo([pedido(usuario_id=None, modalidad="EN_MESA")])
    assert mundo.servicio().acreditar_cuenta_cerrada([1], usuario_id=None) == {"acreditado": 0}
    assert mundo.movimientos.filas == []


def test_cuenta_cerrada_ignora_pedidos_que_no_son_de_mesa():
    mundo = Mundo([pedido(modalidad="DELIVERY")])
    assert mundo.servicio().acreditar_cuenta_cerrada([1], usuario_id=7) == {"acreditado": 0}


# ------------------------------------------------------------------ reembolso
def test_reembolso_revierte_una_sola_vez_y_no_deja_saldo_negativo():
    mundo = Mundo([pedido(total="100")])
    servicio = mundo.servicio()
    servicio.acreditar_pedido_entregado(1)
    mundo.cuentas.filas[7]["saldo_puntos"] = 30  # ya gastó parte
    assert servicio.revertir_por_reembolso(1) == {"revertido": 100}
    assert servicio.revertir_por_reembolso(1) == {"revertido": 0}
    assert mundo.cuentas.filas[7]["saldo_puntos"] == 0 and mundo.cuentas.filas[7]["puntos_12_meses"] == 0
    assert [m["tipo"] for m in mundo.movimientos.filas] == ["GANADO", "REVERTIDO"]


def test_reembolso_de_un_pedido_sin_puntos_no_hace_nada():
    mundo = Mundo([pedido()])
    assert mundo.servicio().revertir_por_reembolso(1) == {"revertido": 0}


# ---------------------------------------------------------------------- canje
def _con_saldo(saldo, nivel="BRONCE", catalogo=(ITEM,)):
    mundo = Mundo(catalogo=catalogo)
    mundo.cuentas.filas[7] = {"usuario_id": 7, "saldo_puntos": saldo, "puntos_12_meses": saldo,
                              "nivel": nivel, "nivel_actualizado_at": None}
    return mundo


def test_canje_descuenta_puntos_y_entrega_un_cupon_con_vencimiento():
    mundo = _con_saldo(250)
    resultado = mundo.servicio().canjear(7, 1)
    assert resultado["saldo_puntos"] == 150 and resultado["cupon"]["estado"] == "DISPONIBLE"
    assert mundo.cuentas.filas[7]["saldo_puntos"] == 150
    assert mundo.cupones.filas[1]["vence_at"] == AHORA_COL + timedelta(days=30)
    assert mundo.movimientos.filas[0]["tipo"] == "CANJEADO" and mundo.movimientos.filas[0]["puntos"] == -100
    assert len(resultado["cupon"]["codigo"]) == 10


def test_canje_rechaza_saldo_insuficiente_nivel_bajo_e_inactivos():
    for mundo, codigo in (
        (_con_saldo(99), 409),
        (_con_saldo(500, "BRONCE", [{**ITEM, "nivel_minimo": "PLATA"}]), 403),
        (_con_saldo(500, "BRONCE", [{**ITEM, "activo": False}]), 409),
    ):
        with pytest.raises(ErrorFidelizacion) as error:
            mundo.servicio().canjear(7, 1)
        assert error.value.status_code == codigo
        assert mundo.cupones.filas == {} and mundo.commits == 0


def test_canje_de_un_item_inexistente_da_404():
    with pytest.raises(ErrorFidelizacion) as error:
        _con_saldo(500).servicio().canjear(7, 99)
    assert error.value.status_code == 404


def test_el_catalogo_del_cliente_explica_por_que_no_puede_canjear():
    mundo = _con_saldo(50, catalogo=[ITEM, {**ITEM, "id": 2, "nivel_minimo": "ORO", "puntos_requeridos": 10}])
    lista = {i["id"]: i for i in mundo.servicio().catalogo_para_cliente(7)}
    assert lista[1]["canjeable"] is False and "Te faltan 50 puntos" in lista[1]["motivo"]
    assert lista[2]["canjeable"] is False and "Oro" in lista[2]["motivo"]


# --------------------------------------------------------------------- cupones
def _cupon(mundo, **cambios):
    cupon = mundo.cupones.crear(7, 1, "CPABC12345", AHORA_COL + timedelta(days=5), AHORA_COL)
    mundo.cupones.filas[cupon["id"]].update(cambios)
    return cupon


def test_validar_cupon_devuelve_el_descuento_sin_consumirlo():
    mundo = Mundo()
    _cupon(mundo, tipo_descuento="PORCENTAJE", valor=Decimal("10"))
    resultado = mundo.servicio().validar_cupon(7, "cpabc12345", Decimal("50"))
    assert resultado["descuento"] == 5.0 and mundo.cupones.filas[1]["estado"] == "DISPONIBLE"


def test_los_codigos_de_cupon_nuevos_nunca_llevan_caracteres_ambiguos():
    from app.core.domain.codigos import ALFABETO_CODIGO

    mundo = Mundo()
    codigos = [ServicioFidelizacion._codigo_unico(mundo.uow()) for _ in range(500)]
    assert all(len(c) == 10 and c.startswith("CP") for c in codigos)
    assert not any(ch in c[2:] for c in codigos for ch in "0O1IL")
    assert all(ch in ALFABETO_CODIGO for c in codigos for ch in c[2:])


def test_un_cupon_emitido_antes_con_caracteres_ambiguos_se_sigue_aplicando():
    mundo = Mundo()
    mundo.cupones.crear(7, 1, "CP0O1ILL0I", AHORA_COL + timedelta(days=5), AHORA_COL)
    resultado = mundo.servicio().validar_cupon(7, "cp0o1ill0i", Decimal("50"))
    assert resultado["descuento"] == 10.0


@pytest.mark.parametrize("cambios,usuario,subtotal,codigo,campo", [
    ({}, 8, "50", 404, "cupon_codigo"),  # ajeno: no se revela
    ({"estado": "USADO"}, 7, "50", 409, "cupon_codigo"),
    ({"estado": "VENCIDO"}, 7, "50", 409, "cupon_codigo"),
    ({"vence_at": AHORA_COL - timedelta(minutes=1)}, 7, "50", 409, "cupon_codigo"),
    ({"monto_minimo_pedido": Decimal("60")}, 7, "50", 422, "cupon_codigo"),
])
def test_cupones_invalidos_se_rechazan_con_un_motivo(cambios, usuario, subtotal, codigo, campo):
    mundo = Mundo()
    _cupon(mundo, **cambios)
    with pytest.raises(ErrorFidelizacion) as error:
        mundo.servicio().validar_cupon(usuario, "CPABC12345", Decimal(subtotal))
    assert error.value.status_code == codigo and error.value.campo == campo


def test_codigo_inexistente_da_404():
    with pytest.raises(ErrorFidelizacion) as error:
        Mundo().servicio().validar_cupon(7, "NOEXISTE", Decimal("10"))
    assert error.value.status_code == 404


def test_reservar_cupon_lo_marca_usado_con_un_update_condicionado():
    mundo = Mundo()
    _cupon(mundo)
    reserva = ReservarCupon(mundo.cupones, Reloj()).reservar(7, "CPABC12345", Decimal("50"))
    assert reserva == {"cupon_id": 1, "descuento": Decimal("10.00")} and mundo.cupones.filas[1]["estado"] == "USADO"
    with pytest.raises(ErrorFidelizacion) as error:
        ReservarCupon(mundo.cupones, Reloj()).reservar(7, "CPABC12345", Decimal("50"))
    assert error.value.status_code == 409


def test_si_otro_proceso_gana_la_carrera_por_el_cupon_se_rechaza():
    mundo = Mundo()
    _cupon(mundo)
    mundo.cupones.fallar_uso = True
    with pytest.raises(ErrorFidelizacion) as error:
        ReservarCupon(mundo.cupones, Reloj()).reservar(7, "CPABC12345", Decimal("50"))
    assert error.value.status_code == 409


def test_cancelar_un_pedido_devuelve_el_cupon_vigente_y_libera_la_columna():
    mundo = Mundo([pedido(estado="CANCELADO", cupon_id=1)])
    _cupon(mundo, estado="USADO")
    assert mundo.servicio().devolver_cupon_de_pedido(1) == {"devuelto": True}
    assert mundo.cupones.filas[1]["estado"] == "DISPONIBLE" and mundo.pedidos.liberados == [1]


def test_cancelar_un_pedido_con_cupon_vencido_lo_deja_vencido():
    mundo = Mundo([pedido(estado="CANCELADO", cupon_id=1)])
    _cupon(mundo, estado="USADO", vence_at=AHORA_COL - timedelta(days=1))
    assert mundo.servicio().devolver_cupon_de_pedido(1) == {"devuelto": False}
    assert mundo.cupones.filas[1]["estado"] == "VENCIDO"


def test_no_devuelve_el_cupon_de_un_pedido_que_no_esta_cancelado_o_sin_cupon():
    mundo = Mundo([pedido(id=1, estado="ENTREGADO", cupon_id=1), pedido(id=2, estado="CANCELADO")])
    _cupon(mundo, estado="USADO")
    assert mundo.servicio().devolver_cupon_de_pedido(1) == {"devuelto": False}
    assert mundo.servicio().devolver_cupon_de_pedido(2) == {"devuelto": False}
    assert mundo.cupones.filas[1]["estado"] == "USADO"


# ----------------------------------------------------------------- tarea diaria
def test_recalculo_diario_baja_el_nivel_si_los_puntos_salen_de_los_12_meses():
    mundo = Mundo()
    mundo.cuentas.filas[7] = {"usuario_id": 7, "saldo_puntos": 800, "puntos_12_meses": 800,
                              "nivel": "PLATA", "nivel_actualizado_at": None}
    mundo.movimientos.filas = [
        {"id": 1, "usuario_id": 7, "tipo": "GANADO", "puntos": 600, "pedido_id": 1,
         "created_at": AHORA_COL - timedelta(days=400)},  # fuera de la ventana
        {"id": 2, "usuario_id": 7, "tipo": "GANADO", "puntos": 200, "pedido_id": 2,
         "created_at": AHORA_COL - timedelta(days=10)},
    ]
    _cupon(mundo, vence_at=AHORA_COL - timedelta(hours=1))
    assert mundo.servicio().recalcular_niveles() == {"niveles_cambiados": 1, "cupones_vencidos": 1}
    assert mundo.cuentas.filas[7]["nivel"] == "BRONCE" and mundo.cuentas.filas[7]["puntos_12_meses"] == 200
    assert mundo.cuentas.filas[7]["saldo_puntos"] == 800  # el saldo gastable no se toca
    assert mundo.nombres() == ["nivel_cambiado"]
    assert mundo.publicados[0][1]["sube"] is False


def test_recalculo_diario_es_idempotente():
    mundo = Mundo()
    mundo.cuentas.filas[7] = {"usuario_id": 7, "saldo_puntos": 0, "puntos_12_meses": 0,
                              "nivel": "BRONCE", "nivel_actualizado_at": None}
    mundo.servicio().recalcular_niveles()
    assert mundo.servicio().recalcular_niveles() == {"niveles_cambiados": 0, "cupones_vencidos": 0}


def _cuenta(mundo, usuario_id, puntos_12, nivel, saldo=0):
    mundo.cuentas.filas[usuario_id] = {"usuario_id": usuario_id, "saldo_puntos": saldo, "puntos_12_meses": puntos_12,
                                       "nivel": nivel, "nivel_actualizado_at": None}
    mundo.movimientos.filas.append({"id": len(mundo.movimientos.filas) + 1, "usuario_id": usuario_id,
                                    "tipo": "GANADO", "puntos": puntos_12, "pedido_id": usuario_id,
                                    "created_at": AHORA_COL - timedelta(days=5)})


def test_guardar_umbrales_recalcula_todas_las_cuentas_en_la_misma_transaccion():
    mundo = Mundo()
    _cuenta(mundo, 7, 300, "BRONCE")     # sube a Plata con el umbral nuevo
    _cuenta(mundo, 8, 100, "BRONCE")     # sigue en Bronce
    _cuenta(mundo, 9, 400, "PLATA")      # baja a Bronce al subir Plata a 450
    auditoria = []
    servicio = ServicioFidelizacion(mundo.uow, Reloj(), lambda *args, **kw: auditoria.append(args))
    servicio.actualizar_niveles({"nivel_plata_min": 250, "nivel_oro_min": 1000}, actor_id=1)
    assert [mundo.cuentas.filas[u]["nivel"] for u in (7, 8, 9)] == ["PLATA", "BRONCE", "PLATA"]
    assert mundo.commits == 1  # parámetros y cuentas en una sola transacción
    assert mundo.nombres() == ["nivel_cambiado"]
    assert auditoria[0][-1]["cuentas_cambiadas_de_nivel"] == 1
    servicio.actualizar_niveles({"nivel_plata_min": 450, "nivel_oro_min": 1000}, actor_id=1)
    assert mundo.cuentas.filas[9]["nivel"] == "BRONCE" and mundo.cuentas.filas[7]["nivel"] == "BRONCE"
    assert auditoria[1][-1]["cuentas_cambiadas_de_nivel"] == 2


def test_mi_cuenta_corrige_y_persiste_un_nivel_desfasado_de_los_umbrales_vigentes():
    mundo = Mundo(parametros={"nivel_plata_min": "250", "nivel_oro_min": "1000"})
    _cuenta(mundo, 7, 300, "BRONCE", saldo=40)
    datos = mundo.servicio().mi_cuenta(7)
    assert datos["nivel"] == "PLATA" and datos["saldo_puntos"] == 40 and datos["puntos_12_meses"] == 300
    assert datos["siguiente_nivel"] == "ORO" and datos["puntos_faltantes"] == 700
    assert mundo.cuentas.filas[7]["nivel"] == "PLATA"
    assert mundo.nombres() == ["nivel_cambiado"]
    mundo.servicio().mi_cuenta(7)  # ya coherente: no vuelve a publicar
    assert mundo.nombres() == ["nivel_cambiado"]


def test_en_el_nivel_maximo_no_hay_siguiente_nivel_ni_umbral():
    mundo = Mundo()
    _cuenta(mundo, 7, 2000, "ORO")
    datos = mundo.servicio().mi_cuenta(7)
    assert datos["siguiente_nivel"] is None and datos["umbral_siguiente"] is None


# ----------------------------------------------------------------- consultas
def test_mi_cuenta_de_un_cliente_nuevo_es_bronce_con_cero_puntos():
    datos = Mundo().servicio().mi_cuenta(7)
    assert datos["saldo_puntos"] == 0 and datos["nivel"] == "BRONCE" and datos["puntos_faltantes"] == 500
    assert datos["multiplicador"] == 1.0 and [n["nivel"] for n in datos["niveles"]] == ["BRONCE", "PLATA", "ORO"]


def test_los_cupones_vencidos_se_muestran_como_vencidos_sin_esperar_a_la_tarea():
    mundo = Mundo()
    _cupon(mundo, vence_at=AHORA_COL - timedelta(minutes=1))
    assert mundo.servicio().cupones(7, "VENCIDO")[0]["estado"] == "VENCIDO"
    assert mundo.servicio().cupones(7, "DISPONIBLE") == []
    with pytest.raises(ErrorFidelizacion):
        mundo.servicio().cupones(7, "X")


# --------------------------------------------------------------------- catálogo
def test_el_catalogo_valida_los_datos_del_administrador():
    base = {"nombre": "S/ 5", "puntos_requeridos": 50, "tipo_descuento": "MONTO", "valor": 5, "vigencia_dias": 10}
    assert validar_item_catalogo(base)["nivel_minimo"] == "BRONCE"
    for malo in ({"puntos_requeridos": 0}, {"valor": 0}, {"tipo_descuento": "X"}, {"vigencia_dias": 0}, {"nombre": " "}):
        with pytest.raises(ErrorFidelizacion):
            validar_item_catalogo({**base, **malo})


def test_un_porcentaje_no_puede_superar_cien_ni_al_editar():
    mundo = Mundo(catalogo=[{**ITEM, "tipo_descuento": "PORCENTAJE", "valor": Decimal("20")}])
    with pytest.raises(ErrorFidelizacion):
        mundo.servicio().editar_item(1, {"valor": 150})
    with pytest.raises(ErrorFidelizacion):
        mundo.servicio().crear_item({"nombre": "Mega", "puntos_requeridos": 10, "tipo_descuento": "PORCENTAJE",
                                     "valor": 101, "vigencia_dias": 5})
    assert mundo.servicio().editar_item(1, {"activo": False})["activo"] is False
    assert mundo.servicio().crear_item({"nombre": "Nuevo", "puntos_requeridos": 10, "tipo_descuento": "MONTO",
                                        "valor": 3, "vigencia_dias": 5})["activo"] is True
