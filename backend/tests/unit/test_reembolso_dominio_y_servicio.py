"""Reembolso de pagos (HU-30): reglas de dominio y servicio con dobles de puertos. Sin Flask ni base de datos."""
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal

import pytest

from app.modules.pagos.application.reembolso import (
    ErrorPasarelaReembolso,
    RechazoPasarelaReembolso,
    ResultadoPasarela,
    ServicioReembolsos,
)
from app.modules.pagos.domain.reembolso import (
    ErrorReembolso,
    clave_idempotencia,
    efecto_en_pedido,
    enmascarar,
    evaluar_elegibilidad,
    usa_pasarela_simulada,
    validar_motivo,
)
from app.modules.pagos.infrastructure.reembolso_gateway import ReembolsoSimulado, SelectorPasarelaReembolso


# ------------------------------------------------------------------------------------------------ dominio
@pytest.mark.parametrize(
    "estado, cancela, stock, cupon",
    [
        ("RECIBIDO", True, True, True),
        ("EN_PREPARACION", True, False, True),
        ("LISTO", True, False, True),
        ("ENTREGADO", False, False, False),
        ("CANCELADO", False, False, False),
    ],
)
def test_efecto_en_el_pedido_segun_su_estado(estado, cancela, stock, cupon):
    efecto = efecto_en_pedido(estado)
    assert (efecto.cancela, efecto.revierte_stock, efecto.devuelve_cupon) == (cancela, stock, cupon)


def _pago(**cambios):
    base = {"id": 1, "pedido_id": 10, "estado": "CONFIRMADO", "canal": "ONLINE", "metodo": "TARJETA",
            "monto": Decimal("38.50"), "mp_payment_id": "123456789"}
    base.update(cambios)
    return base


@pytest.mark.parametrize("metodo", ["TARJETA", "YAPE"])
def test_elegibles(metodo):
    evaluar_elegibilidad(_pago(metodo=metodo), "RECOJO")


@pytest.mark.parametrize(
    "pago, modalidad, codigo, estado_http",
    [
        (_pago(metodo="PAGOEFECTIVO"), "RECOJO", "METODO_NO_REEMBOLSABLE", 422),
        (_pago(metodo="EFECTIVO"), "RECOJO", "METODO_NO_REEMBOLSABLE", 422),
        (_pago(canal="PRESENCIAL"), "RECOJO", "METODO_NO_REEMBOLSABLE", 422),
        (_pago(), "EN_MESA", "METODO_NO_REEMBOLSABLE", 422),
        (_pago(estado="REEMBOLSADO"), "RECOJO", "YA_REEMBOLSADO", 409),
        (_pago(estado="PENDIENTE"), "RECOJO", "PAGO_NO_CONFIRMADO", 409),
        (_pago(estado="FALLIDO"), "RECOJO", "PAGO_NO_CONFIRMADO", 409),
    ],
)
def test_no_elegibles(pago, modalidad, codigo, estado_http):
    with pytest.raises(ErrorReembolso) as error:
        evaluar_elegibilidad(pago, modalidad)
    assert (error.value.codigo, error.value.status_code) == (codigo, estado_http)


def test_la_clave_de_idempotencia_es_determinista_por_pago():
    assert clave_idempotencia(7) == clave_idempotencia(7) != clave_idempotencia(8)


def test_enmascarar_y_motivo():
    assert enmascarar("1234567890") == "***7890" and enmascarar(None) == ""
    assert validar_motivo("  pedido equivocado ") == "pedido equivocado" and validar_motivo(None) is None
    with pytest.raises(ErrorReembolso):
        validar_motivo("x" * 201)


# ------------------------------------------------- selección del adaptador (4.2): «dev-» solo fuera de producción
class PasarelaEspia:
    def __init__(self):
        self.llamadas = 0

    def reembolsar_total(self, *a, **k):
        self.llamadas += 1
        return ResultadoPasarela("rf1", Decimal("38.50"))


def test_un_id_dev_en_produccion_es_un_error_y_no_invoca_ningun_adaptador():
    mercado_pago, simulado = PasarelaEspia(), PasarelaEspia()
    selector = SelectorPasarelaReembolso(lambda: "production", mercado_pago, simulado)
    with pytest.raises(ErrorReembolso) as error:
        selector.para("dev-abc123")
    assert error.value.codigo == "PAGO_DE_PRUEBA_EN_PRODUCCION"
    assert mercado_pago.llamadas == 0 and simulado.llamadas == 0


@pytest.mark.parametrize("entorno", ["development", "testing"])
def test_un_id_dev_fuera_de_produccion_usa_el_simulado(entorno):
    mercado_pago, simulado = PasarelaEspia(), PasarelaEspia()
    assert SelectorPasarelaReembolso(lambda: entorno, mercado_pago, simulado).para("dev-abc") is simulado


@pytest.mark.parametrize("entorno", ["development", "testing", "production"])
def test_los_ids_reales_van_siempre_a_mercado_pago(entorno):
    mercado_pago, simulado = PasarelaEspia(), PasarelaEspia()
    assert SelectorPasarelaReembolso(lambda: entorno, mercado_pago, simulado).para("1234567890") is mercado_pago
    assert usa_pasarela_simulada("1234567890", entorno) is False


def test_el_simulado_devuelve_un_id_ficticio_sin_red():
    resultado = ReembolsoSimulado().reembolsar_total("dev-x", Decimal("10"), "clave")
    assert resultado.reembolso_id.startswith("dev-refund-") and resultado.monto == Decimal("10")


# ------------------------------------------------------------------------------------------------ servicio
class Repo:
    def __init__(self, pago, pedido, sede_del_pago=1):
        self.pago, self.pedido, self._sede = pago, pedido, sede_del_pago
        self.llamadas: list[str] = []
        self.marcado = None

    @contextmanager
    def transaccion(self):
        self.llamadas.append("tx:inicio")
        yield
        self.llamadas.append("tx:commit")

    def bloquear_pago(self, pago_id):
        self.llamadas.append("bloquear_pago")
        return self.pago

    def bloquear_pedido(self, pedido_id):
        self.llamadas.append("bloquear_pedido")
        return self.pedido

    def sede_del_pago(self, pago_id):
        return self._sede

    def marcar_reembolsado(self, pago_id, reembolso_id, instante, usuario_id):
        self.llamadas.append("marcar_pago")
        self.marcado = (pago_id, reembolso_id, instante, usuario_id)

    def marcar_pedido_reembolsado(self, pedido_id):
        self.llamadas.append("marcar_pedido")


class Cancelacion:
    def __init__(self):
        self.llamadas = []

    def cancelar(self, pedido_id, motivo, actor_id, revertir_stock):
        self.llamadas.append((pedido_id, motivo, actor_id, revertir_stock))
        return {"pedido_id": pedido_id, "estado": "CANCELADO"}


class Pasarela:
    def __init__(self, resultado=None, error=None, repo=None):
        self.resultado, self.error, self.llamadas, self.repo = resultado, error, [], repo

    def reembolsar_total(self, mp_payment_id, monto, clave):
        if self.repo is not None:
            self.repo.llamadas.append("pasarela")
        self.llamadas.append((mp_payment_id, monto, clave))
        if self.error:
            raise self.error
        return self.resultado or ResultadoPasarela("refund-9999", Decimal(str(monto)))


class Selector:
    def __init__(self, pasarela):
        self.pasarela = pasarela

    def para(self, mp_payment_id):
        return self.pasarela


class Reloj:
    def now(self):
        return datetime(2026, 11, 8, 21, 5)


def armar(estado_pedido="RECIBIDO", pasarela=None, pago=None, modalidad="RECOJO", sede=1):
    pedido = {"id": 10, "codigo": "RA-TEST001", "sede_id": sede, "estado": estado_pedido, "modalidad": modalidad}
    repo = Repo(pago or _pago(), pedido)
    pasarela = pasarela or Pasarela(repo=repo)
    pasarela.repo = repo
    cancelacion, eventos, auditoria = Cancelacion(), [], []
    servicio = ServicioReembolsos(
        repositorio=repo, selector=Selector(pasarela), cancelacion=cancelacion, clock=Reloj(),
        publicar=lambda nombre, datos: eventos.append((nombre, datos)),
        auditar=lambda *a: auditoria.append(a),
    )
    return servicio, repo, pasarela, cancelacion, eventos, auditoria


def test_exito_en_recibido_cancela_revierte_stock_y_publica_una_vez():
    servicio, repo, pasarela, cancelacion, eventos, auditoria = armar("RECIBIDO")
    resultado = servicio.reembolsar(1, origen="admin", usuario_id=5, motivo="Pedido equivocado")
    assert resultado["pago"]["estado"] == "REEMBOLSADO" and resultado["pedido"]["estado"] == "CANCELADO"
    assert resultado["pedido"]["estado_pago"] == "REEMBOLSADO"
    assert cancelacion.llamadas == [(10, "Reembolsado: Pedido equivocado", 5, True)]
    assert [n for n, _ in eventos] == ["pedido_estado_cambiado", "pago_reembolsado"]
    assert eventos[1][1]["origen"] == "admin" and eventos[1][1]["pedido_id"] == 10
    assert repo.marcado[1] == "refund-9999" and repo.marcado[3] == 5
    # Auditoría (RN-16): entidad pagos, con motivo, estado previo del pedido y el id de reembolso enmascarado.
    usuario, sede, accion, entidad, entidad_id, antes, despues = auditoria[0]
    assert (usuario, sede, accion, entidad, entidad_id) == (5, 1, "REEMBOLSAR", "pagos", 1)
    assert despues["motivo"] == "Pedido equivocado" and despues["estado_pedido_previo"] == "RECIBIDO"
    assert despues["reembolso_id"] == "***9999" and "refund-9999" not in str(auditoria)


def test_el_orden_de_bloqueos_es_pago_primero_y_luego_pedido_y_antes_de_llamar_a_la_pasarela():
    servicio, repo, *_ = armar()
    servicio.reembolsar(1, origen="admin", usuario_id=5)
    assert repo.llamadas.index("bloquear_pago") < repo.llamadas.index("bloquear_pedido") < repo.llamadas.index("pasarela")
    assert repo.llamadas.index("pasarela") < repo.llamadas.index("marcar_pago") < repo.llamadas.index("tx:commit")


@pytest.mark.parametrize(
    "estado, cancela, stock",
    [("EN_PREPARACION", True, False), ("LISTO", True, False), ("ENTREGADO", False, False), ("CANCELADO", False, False)],
)
def test_efecto_segun_el_estado_del_pedido(estado, cancela, stock):
    servicio, _, _, cancelacion, eventos, _ = armar(estado)
    resultado = servicio.reembolsar(1, origen="admin", usuario_id=5)
    assert bool(cancelacion.llamadas) is cancela
    if cancela:
        assert cancelacion.llamadas[0][3] is stock and resultado["pedido"]["estado"] == "CANCELADO"
    else:
        assert resultado["pedido"]["estado"] == estado
    assert [n for n, _ in eventos].count("pago_reembolsado") == 1


def test_sin_usuario_no_se_audita_y_reembolsado_por_queda_nulo():
    servicio, repo, _, _, _, auditoria = armar()
    servicio.reembolsar(1, origen="cancelacion_cliente", exigir_pedido_recibido=True)
    assert auditoria == [] and repo.marcado[3] is None


@pytest.mark.parametrize(
    "error, codigo, estado_http",
    [
        (ErrorPasarelaReembolso("timeout"), "ERROR_PASARELA", 502),
        (RechazoPasarelaReembolso("no admite"), "REEMBOLSO_RECHAZADO", 422),
    ],
)
def test_si_la_pasarela_falla_no_cambia_nada_ni_se_publica(error, codigo, estado_http):
    servicio, repo, pasarela, cancelacion, eventos, auditoria = armar(pasarela=Pasarela(error=error))
    with pytest.raises(ErrorReembolso) as capturado:
        servicio.reembolsar(1, origen="admin", usuario_id=5)
    assert (capturado.value.codigo, capturado.value.status_code) == (codigo, estado_http)
    assert repo.marcado is None and cancelacion.llamadas == [] and eventos == [] and auditoria == []
    assert "marcar_pago" not in repo.llamadas


def test_si_mercado_pago_dice_que_ya_estaba_reembolsado_converge_y_completa_la_base():
    pasarela = Pasarela(resultado=ResultadoPasarela("refund-1111", Decimal("38.50"), ya_reembolsado=True))
    servicio, repo, _, _, eventos, _ = armar(pasarela=pasarela)
    resultado = servicio.reembolsar(1, origen="admin", usuario_id=5)
    assert resultado["pago"]["estado"] == "REEMBOLSADO" and repo.marcado[1] == "refund-1111"
    assert [n for n, _ in eventos].count("pago_reembolsado") == 1


def test_un_monto_reembolsado_distinto_al_del_pago_no_lo_marca_reembolsado():
    pasarela = Pasarela(resultado=ResultadoPasarela("refund-2222", Decimal("10.00")))
    servicio, repo, _, cancelacion, eventos, _ = armar(pasarela=pasarela)
    with pytest.raises(ErrorReembolso) as error:
        servicio.reembolsar(1, origen="admin", usuario_id=5)
    assert error.value.codigo == "ERROR_PASARELA" and "monto" in error.value.mensaje
    assert repo.marcado is None and cancelacion.llamadas == [] and eventos == []


@pytest.mark.parametrize(
    "pago, codigo",
    [
        (_pago(metodo="PAGOEFECTIVO"), "METODO_NO_REEMBOLSABLE"),
        (_pago(canal="PRESENCIAL", metodo="EFECTIVO"), "METODO_NO_REEMBOLSABLE"),
        (_pago(estado="PENDIENTE"), "PAGO_NO_CONFIRMADO"),
        (_pago(estado="REEMBOLSADO"), "YA_REEMBOLSADO"),
    ],
)
def test_no_elegibles_no_llaman_a_la_pasarela(pago, codigo):
    servicio, repo, pasarela, _, eventos, _ = armar(pago=pago)
    with pytest.raises(ErrorReembolso) as error:
        servicio.reembolsar(1, origen="admin", usuario_id=5)
    assert error.value.codigo == codigo and pasarela.llamadas == [] and eventos == []


def test_pedido_en_mesa_no_se_reembolsa():
    servicio, _, pasarela, _, _, _ = armar(modalidad="EN_MESA")
    with pytest.raises(ErrorReembolso) as error:
        servicio.reembolsar(1, origen="admin", usuario_id=5)
    assert error.value.codigo == "METODO_NO_REEMBOLSABLE" and pasarela.llamadas == []


def test_el_pago_de_otra_sede_da_404_uniforme_sin_bloquear_ni_llamar():
    servicio, repo, pasarela, _, _, _ = armar(sede=2)
    repo._sede = 2
    with pytest.raises(ErrorReembolso) as error:
        servicio.reembolsar(1, origen="admin", usuario_id=5, sede_alcance=1)
    assert error.value.status_code == 404 and pasarela.llamadas == [] and "bloquear_pago" not in repo.llamadas


def test_cancelacion_del_cliente_exige_pedido_recibido_y_no_llama_a_la_pasarela_si_cambio():
    servicio, _, pasarela, _, eventos, _ = armar("EN_PREPARACION")
    with pytest.raises(ErrorReembolso) as error:
        servicio.reembolsar(1, origen="cancelacion_cliente", exigir_pedido_recibido=True)
    assert error.value.codigo == "PEDIDO_NO_CANCELABLE" and error.value.status_code == 422
    assert pasarela.llamadas == [] and eventos == []


def test_se_envia_la_clave_derivada_del_pago_y_el_monto_exacto():
    servicio, _, pasarela, *_ = armar()
    servicio.reembolsar(1, origen="admin", usuario_id=5)
    assert pasarela.llamadas == [("123456789", Decimal("38.50"), clave_idempotencia(1))]
