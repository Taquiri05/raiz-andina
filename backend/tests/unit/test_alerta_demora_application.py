"""Alerta de pedido demorado con fakes: sin Flask, base de datos ni Redis."""
from datetime import datetime, timedelta

from app.core.application import AfterCommitEvents
from app.core.domain.paginacion import Paginacion
from app.modules.pedidos.application import AlertarPedidosDemorados, ListarAlertasDemoraDelDia
from app.modules.pedidos.domain import PedidoEnCurso, esta_demorado, normalizar_umbral

AHORA = datetime(2026, 11, 6, 14, 0, 0)


class RelojFijo:
    def now(self):
        return AHORA


def pedido(id=1, sede_id=1, estado="RECIBIDO", hace_min=20, pagado_hace_min=None):
    return PedidoEnCurso(
        id=id,
        codigo=f"RA-{id:07d}",
        sede_id=sede_id,
        estado=estado,
        estado_cambiado_at=AHORA - timedelta(minutes=hace_min),
        pagado_at=None if pagado_hace_min is None else AHORA - timedelta(minutes=pagado_hace_min),
    )


class RepoFalso:
    def __init__(self, pedidos, umbrales=None):
        self.pedidos = pedidos
        self.umbrales = umbrales or {}
        self.registradas = {}

    def pedidos_sin_alerta(self):
        return [p for p in self.pedidos if (p.id, p.estado) not in self.registradas]

    def umbral_minutos(self, sede_id):
        return self.umbrales.get(sede_id, 15)

    def registrar_si_nueva(self, pedido, umbral_min, alertado_at):
        clave = (pedido.id, pedido.estado)
        if clave in self.registradas:
            return False
        self.registradas[clave] = (umbral_min, alertado_at)
        return True

    def listar_en_rango(self, sede_id, desde, hasta, paginacion=None):
        filas = [{"pedido_id": k[0], "estado": k[1]} for k in self.registradas]
        if paginacion is None:
            return filas
        return filas[paginacion.desplazamiento:paginacion.desplazamiento + paginacion.page_size]

    def contar_en_rango(self, sede_id, desde, hasta):
        return len(self.registradas)


class UowFalso:
    def __init__(self, repo, publicados):
        self.alertas = repo
        self.events = AfterCommitEvents()
        self._publicados = publicados
        self.commits = 0

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def commit(self):
        self.commits += 1
        self._publicados.extend(self.events.drain())

    def rollback(self):
        self.events.discard()


def ejecutar(pedidos, umbrales=None, repo=None):
    repo = repo or RepoFalso(pedidos, umbrales)
    publicados, uows = [], []

    def fabrica():
        uows.append(UowFalso(repo, publicados))
        return uows[-1]

    total = AlertarPedidosDemorados(fabrica, RelojFijo()).ejecutar()
    return total, publicados, repo, uows


def test_alerta_un_pedido_que_supera_el_umbral_y_publica_tras_el_commit():
    total, publicados, _, uows = ejecutar([pedido(hace_min=16)])
    assert total == 1
    assert uows[0].commits == 1
    assert [e.nombre for e in publicados] == ["pedido_demorado"]
    datos = publicados[0].datos
    assert datos["pedido_id"] == 1 and datos["sede_id"] == 1 and datos["estado"] == "RECIBIDO"
    assert datos["umbral_min"] == 15 and datos["demora_min"] == 16


def test_no_alerta_dentro_del_umbral_ni_exactamente_en_el_limite():
    total, publicados, _, _ = ejecutar([pedido(id=1, hace_min=14), pedido(id=2, hace_min=15)])
    assert total == 0 and publicados == []


def test_una_sola_alerta_por_pedido_y_estado_aunque_corra_dos_veces():
    repo = RepoFalso([pedido(hace_min=30)])
    primero, _, _, _ = ejecutar(None, repo=repo)
    segundo, publicados, _, _ = ejecutar(None, repo=repo)
    assert (primero, segundo) == (1, 0)
    assert publicados == []


def test_el_mismo_pedido_vuelve_a_alertar_al_cambiar_de_estado():
    repo = RepoFalso([pedido(estado="RECIBIDO", hace_min=30)])
    ejecutar(None, repo=repo)
    repo.pedidos = [pedido(estado="EN_PREPARACION", hace_min=30)]
    total, _, _, _ = ejecutar(None, repo=repo)
    assert total == 1 and set(repo.registradas) == {(1, "RECIBIDO"), (1, "EN_PREPARACION")}


def test_si_otro_proceso_ya_registro_la_alerta_no_se_publica_evento():
    repo = RepoFalso([pedido(hace_min=30)])
    repo.registradas[(1, "RECIBIDO")] = (15, AHORA)
    repo.pedidos_sin_alerta = lambda: repo.pedidos  # simula la carrera
    total, publicados, _, _ = ejecutar(None, repo=repo)
    assert total == 0 and publicados == []


def test_los_estados_finales_nunca_alertan():
    for estado in ("ENTREGADO", "CANCELADO"):
        assert not esta_demorado(pedido(estado=estado, hace_min=999), AHORA, 15)
    total, _, _, _ = ejecutar([pedido(id=1, estado="ENTREGADO", hace_min=99)])
    assert total == 0


def test_cada_sede_usa_su_propio_umbral():
    total, publicados, _, _ = ejecutar(
        [pedido(id=1, sede_id=1, hace_min=10), pedido(id=2, sede_id=2, hace_min=10)],
        umbrales={1: 5, 2: 30},
    )
    assert total == 1 and publicados[0].datos["pedido_id"] == 1


def test_un_pedido_pagado_tarde_cuenta_desde_el_pago():
    reciente = pedido(hace_min=40, pagado_hace_min=5)
    antiguo = pedido(id=2, hace_min=40, pagado_hace_min=20)
    assert not esta_demorado(reciente, AHORA, 15)
    assert esta_demorado(antiguo, AHORA, 15)


def test_una_marca_de_pago_futura_se_ignora():
    futuro = PedidoEnCurso(1, "RA-1", 1, "RECIBIDO", AHORA - timedelta(minutes=30), AHORA + timedelta(hours=5))
    assert esta_demorado(futuro, AHORA, 15)


def test_normalizar_umbral_cae_al_defecto_con_valores_invalidos():
    assert normalizar_umbral("20") == 20
    for malo in (None, "", "abc", "0", "-3"):
        assert normalizar_umbral(malo) == 15


def test_listar_del_dia_delega_en_el_repositorio():
    repo = RepoFalso([pedido(hace_min=30)])
    ejecutar(None, repo=repo)
    lista = ListarAlertasDemoraDelDia(lambda: UowFalso(repo, []), RelojFijo()).ejecutar(1)
    assert lista == [{"pedido_id": 1, "estado": "RECIBIDO"}]


def test_listar_paginado_devuelve_total_y_pagina_solicitada():
    repo = RepoFalso([pedido(id=i, hace_min=30) for i in range(1, 6)])
    ejecutar(None, repo=repo)
    caso = ListarAlertasDemoraDelDia(lambda: UowFalso(repo, []), RelojFijo())
    pagina = caso.ejecutar(1, Paginacion(page=2, page_size=2))
    assert pagina["total"] == 5 and pagina["pages"] == 3
    assert pagina["page"] == 2 and pagina["page_size"] == 2
    assert [a["pedido_id"] for a in pagina["items"]] == [3, 4]


# --- Rango del listado: MySQL redondea DATETIME(0) al segundo más cercano, así que una alerta
# --- recién creada puede quedar con un alertado_at hasta 0,5 s posterior a "ahora".
class RepoConAlertas:
    """Aplica el rango como lo hace el repositorio real: desde inclusivo, hasta exclusivo."""

    def __init__(self, alertas):
        self.alertas = alertas
        self.rango = None

    def listar_en_rango(self, sede_id, desde, hasta):
        self.rango = (desde, hasta)
        return [a for a in self.alertas if desde <= a["alertado_at"] < hasta]


class RelojEn:
    def __init__(self, instante):
        self.instante = instante

    def now(self):
        return self.instante


def listar_con(alertas, ahora):
    repo = RepoConAlertas(alertas)
    lista = ListarAlertasDemoraDelDia(lambda: UowFalso(repo, []), RelojEn(ahora)).ejecutar(1)
    return lista, repo


def test_listar_incluye_una_alerta_redondeada_hacia_adelante():
    # Se alertó a las 09:01:05.55; MySQL guardó 09:01:06. Se lista a las 09:01:05.84.
    alerta = {"pedido_id": 1, "alertado_at": datetime(2026, 11, 8, 9, 1, 6)}
    lista, _ = listar_con([alerta], datetime(2026, 11, 8, 9, 1, 5, 840000))
    assert lista == [alerta]


def test_listar_acota_el_dia_con_limite_superior_exclusivo():
    antes = {"pedido_id": 1, "alertado_at": datetime(2026, 11, 8, 23, 59, 59)}
    ayer = {"pedido_id": 2, "alertado_at": datetime(2026, 11, 7, 23, 59, 59)}
    manana = {"pedido_id": 3, "alertado_at": datetime(2026, 11, 9, 0, 0, 0)}
    lista, repo = listar_con([antes, ayer, manana], datetime(2026, 11, 8, 12, 0, 0, 500000))
    assert lista == [antes]
    assert repo.rango == (datetime(2026, 11, 8, 0, 0, 0), datetime(2026, 11, 9, 0, 0, 0))
