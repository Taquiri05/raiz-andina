"""Servicio de la lista de espera (HU-38) con dobles de los puertos: FIFO, invariante por franja y ciclo."""
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta

import pytest

from app.modules.lista_espera.application.service import CredencialEntrada, ServicioListaEspera
from app.modules.lista_espera.domain import reglas as r

DIA = date(2026, 12, 1)
AHORA = datetime(2026, 11, 20, 10, 0, 0)  # el día de la lista de espera queda lejos: la anticipación no estorba


class RepoFalso:
    def __init__(self):
        self.filas: list[dict] = []
        self.parametros = {}
        self.sede = {"id": 1, "activa": True}
        self.siguiente = 1
        self.bloqueos = []

    @contextmanager
    def transaccion(self):
        yield

    def obtener_sede(self, sede_id, *, bloquear=False):
        if bloquear:
            self.bloqueos.append(sede_id)
        return self.sede if self.sede and self.sede["id"] == sede_id else None

    def obtener_parametro(self, clave, defecto):
        return self.parametros.get(clave, defecto)

    def obtener_perfil(self, usuario_id):
        return {"nombre": "Ana", "telefono": "999888777"}

    def crear(self, datos):
        fila = {**datos, "id": self.siguiente, "estado": "ESPERANDO", "notificado_at": None,
                "created_at": AHORA + timedelta(seconds=self.siguiente)}
        self.siguiente += 1
        self.filas.append(fila)
        return dict(fila)

    def agregar(self, hora, estado="ESPERANDO", id_=None, creada=None, notificado_at=None, num=2, usuario_id=None, contacto="999111222"):
        fila = {
            "id": id_ or self.siguiente, "sede_id": 1, "usuario_id": usuario_id, "cliente_nombre": "X",
            "cliente_contacto": contacto, "token_hash": r.hash_token("t"), "fecha": DIA, "hora": hora,
            "num_personas": num, "tipo_ocasion": "familiar", "estado": estado, "notificado_at": notificado_at,
            "created_at": creada or AHORA + timedelta(seconds=self.siguiente),
        }
        self.siguiente = max(self.siguiente, fila["id"]) + 1
        self.filas.append(fila)
        return fila

    def _con(self, **filtros):
        return [dict(f) for f in self.filas if all(f[k] == v for k, v in filtros.items())]

    def obtener(self, entrada_id, *, bloquear=False):
        return next((dict(f) for f in self.filas if f["id"] == entrada_id), None)

    def listar_activas_de_usuario(self, usuario_id):
        return [dict(f) for f in self.filas if f["usuario_id"] == usuario_id and f["estado"] in r.ESTADOS_ACTIVOS]

    def listar(self, sede_id, fecha, estado, *, bloquear=False):
        return sorted(self._con(sede_id=sede_id, fecha=fecha, estado=estado), key=lambda f: (f["created_at"], f["id"]))

    def listar_notificadas_de_identidad(self, sede_id, fecha, usuario_id, contacto):
        return [
            dict(f) for f in self.filas
            if f["sede_id"] == sede_id and f["fecha"] == fecha and f["estado"] == "NOTIFICADO"
            and ((usuario_id is not None and f["usuario_id"] == usuario_id)
                 or (usuario_id is None and f["usuario_id"] is None and f["cliente_contacto"] == contacto))
        ]

    def _de_identidad(self, f, usuario_id, contacto):
        return f["usuario_id"] == usuario_id if usuario_id is not None else (f["usuario_id"] is None and f["cliente_contacto"] == contacto)

    def contar_activas(self, usuario_id, contacto):
        return sum(1 for f in self.filas if self._de_identidad(f, usuario_id, contacto) and f["estado"] in r.ESTADOS_ACTIVOS)

    def existe_duplicada(self, usuario_id, contacto, sede_id, fecha, hora):
        return any(
            self._de_identidad(f, usuario_id, contacto) and f["sede_id"] == sede_id and f["fecha"] == fecha
            and f["hora"] == hora and f["estado"] in r.ESTADOS_ACTIVOS
            for f in self.filas
        )

    def cambiar_estado(self, entrada_id, estado, notificado_at=None):
        for f in self.filas:
            if f["id"] == entrada_id:
                f["estado"] = estado
                if notificado_at is not None:
                    f["notificado_at"] = notificado_at

    def sedes_con_entradas_activas(self):
        return sorted({f["sede_id"] for f in self.filas if f["estado"] in r.ESTADOS_ACTIVOS})

    def fechas_con_esperando(self, sede_id, desde):
        return sorted({f["fecha"] for f in self.filas if f["estado"] == "ESPERANDO" and f["fecha"] >= desde})

    def listar_vencidas(self, sede_id):
        return [dict(f) for f in self.filas if f["sede_id"] == sede_id and f["estado"] in r.ESTADOS_ACTIVOS]

    def estado_de(self, id_):
        return next(f["estado"] for f in self.filas if f["id"] == id_)


class ReservasFalso:
    """`libres` recibe (hora, num_personas, tipo) y devuelve cuántas mesas están libres; cuenta las llamadas."""

    def __init__(self, libres=lambda hora, n, tipo: 0, hay_mesa=True):
        self.libres, self.hay_mesa, self.llamadas = libres, hay_mesa, 0

    def contar_mesas_disponibles(self, sede_id, fecha, hora, num_personas, tipo_ocasion):
        self.llamadas += 1
        return self.libres(hora, num_personas, tipo_ocasion)

    def existe_mesa_adecuada(self, sede_id, num_personas, tipo_ocasion):
        return self.hay_mesa

    def bloqueo_minutos(self):
        return 120

    def anticipacion_minutos(self):
        return 60

    def validar_horario(self, sede_id, hora):
        pass

    def validar_anticipacion(self, fecha, hora):
        pass


def _servicio(repo, reservas, publicados=None):
    return ServicioListaEspera(
        repo, reservas, reloj=lambda: AHORA, publicar=(lambda e, d: publicados.append((e, d))) if publicados is not None else None
    )


def _datos(hora=time(19, 0), **extra):
    base = {"sede_id": 1, "fecha": DIA, "hora": hora, "num_personas": 4, "tipo_ocasion": "familiar",
            "cliente_nombre": "Rosa", "cliente_contacto": "987 654 321"}
    base.update(extra)
    return base


# --- FIFO, invariante y cascada ---------------------------------------------------------------------

def test_avisa_en_orden_fifo_y_desempata_por_id():
    repo = RepoFalso()
    mismo = AHORA
    repo.agregar(time(13, 0), id_=9, creada=mismo)
    repo.agregar(time(13, 0), id_=4, creada=mismo)
    repo.agregar(time(13, 0), id_=6, creada=mismo - timedelta(seconds=5))
    _servicio(repo, ReservasFalso(libres=lambda h, n, t: 1)).procesar_liberacion(1, DIA)
    assert repo.estado_de(6) == "NOTIFICADO"          # la más antigua
    assert repo.estado_de(4) == repo.estado_de(9) == "ESPERANDO"


def test_con_una_mesa_libre_avisa_a_una_sola_aunque_haya_varias():
    repo = RepoFalso()
    for _ in range(3):
        repo.agregar(time(13, 0))
    publicados = []
    n = _servicio(repo, ReservasFalso(libres=lambda h, n, t: 1), publicados).procesar_liberacion(1, DIA)
    assert n == 1 and [f["estado"] for f in repo.filas].count("NOTIFICADO") == 1
    assert [d["estado"] for _, d in publicados] == ["NOTIFICADO"]


def test_avisa_a_tantas_entradas_como_mesas_libres_y_nunca_mas():
    repo = RepoFalso()
    for _ in range(3):
        repo.agregar(time(13, 0))
    _servicio(repo, ReservasFalso(libres=lambda h, n, t: 2)).procesar_liberacion(1, DIA)
    assert [f["estado"] for f in repo.filas].count("NOTIFICADO") == 2
    assert repo.filas[2]["estado"] == "ESPERANDO"


def test_salta_las_entradas_que_no_tienen_mesa_adecuada_y_avisa_a_la_siguiente():
    repo = RepoFalso()
    repo.agregar(time(13, 0), num=12)    # nadie le cabe: 0 mesas para 12 personas
    repo.agregar(time(13, 0), num=2)
    _servicio(repo, ReservasFalso(libres=lambda h, n, t: 1 if n <= 4 else 0)).procesar_liberacion(1, DIA)
    assert repo.filas[0]["estado"] == "ESPERANDO" and repo.filas[1]["estado"] == "NOTIFICADO"


def test_una_notificada_a_las_13_no_bloquea_a_otra_de_las_20_pero_si_a_otra_de_las_13_30():
    repo = RepoFalso()
    repo.agregar(time(13, 0))
    repo.agregar(time(13, 30))
    repo.agregar(time(20, 0))
    _servicio(repo, ReservasFalso(libres=lambda h, n, t: 1)).procesar_liberacion(1, DIA)
    estados = [f["estado"] for f in repo.filas]
    assert estados == ["NOTIFICADO", "ESPERANDO", "NOTIFICADO"]  # la de las 13:30 espera; la de las 20:00 no


def test_franjas_contiguas_no_compiten():
    repo = RepoFalso()
    repo.agregar(time(13, 0))
    repo.agregar(time(15, 0))   # empieza justo cuando termina la anterior
    _servicio(repo, ReservasFalso(libres=lambda h, n, t: 1)).procesar_liberacion(1, DIA)
    assert [f["estado"] for f in repo.filas] == ["NOTIFICADO", "NOTIFICADO"]


def test_no_avisa_a_canceladas_expiradas_ni_convertidas():
    repo = RepoFalso()
    for estado in ("CANCELADA", "EXPIRADA", "CONVERTIDA"):
        repo.agregar(time(13, 0), estado=estado)
    n = _servicio(repo, ReservasFalso(libres=lambda h, n, t: 5)).procesar_liberacion(1, DIA)
    assert n == 0 and [f["estado"] for f in repo.filas] == ["CANCELADA", "EXPIRADA", "CONVERTIDA"]


def test_no_avisa_si_ya_no_admite_reserva_por_anticipacion():
    repo = RepoFalso()
    repo.agregar(time(10, 30))     # el reloj del servicio es del 20/11, pero aquí la fecha es hoy y faltan 30 min
    repo.filas[0]["fecha"] = AHORA.date()
    repo.filas[0]["hora"] = time(10, 30)
    n = _servicio(repo, ReservasFalso(libres=lambda h, n, t: 1)).procesar_liberacion(1, AHORA.date())
    assert n == 0


def test_el_procesamiento_toma_primero_el_bloqueo_de_la_sede_y_no_toca_mesas():
    repo = RepoFalso()
    repo.agregar(time(13, 0))
    _servicio(repo, ReservasFalso(libres=lambda h, n, t: 1)).procesar_liberacion(1, DIA)
    assert repo.bloqueos == [1]


def test_cascada_tras_expirar_una_notificada_se_avisa_a_la_siguiente():
    repo = RepoFalso()
    repo.agregar(time(13, 0), estado="NOTIFICADO", notificado_at=AHORA - timedelta(minutes=20))
    repo.agregar(time(13, 0))
    resumen = _servicio(repo, ReservasFalso(libres=lambda h, n, t: 1)).ejecutar_ciclo()
    assert repo.filas[0]["estado"] == "EXPIRADA" and repo.filas[1]["estado"] == "NOTIFICADO"
    assert resumen == {"expiradas": 1, "notificadas": 1}


def test_una_notificada_vigente_bloquea_el_aviso_de_la_siguiente():
    repo = RepoFalso()
    repo.agregar(time(13, 0), estado="NOTIFICADO", notificado_at=AHORA - timedelta(minutes=5))
    repo.agregar(time(13, 0))
    _servicio(repo, ReservasFalso(libres=lambda h, n, t: 1)).ejecutar_ciclo()
    assert repo.filas[0]["estado"] == "NOTIFICADO" and repo.filas[1]["estado"] == "ESPERANDO"


def test_el_ciclo_expira_las_esperando_que_ya_no_admiten_reserva():
    repo = RepoFalso()
    fila = repo.agregar(time(10, 30))
    fila["fecha"] = AHORA.date()
    _servicio(repo, ReservasFalso()).ejecutar_ciclo()
    assert repo.estado_de(fila["id"]) == "EXPIRADA"


def test_el_ciclo_es_idempotente():
    repo = RepoFalso()
    repo.agregar(time(13, 0), estado="NOTIFICADO", notificado_at=AHORA - timedelta(minutes=20))
    repo.agregar(time(13, 0))
    servicio = _servicio(repo, ReservasFalso(libres=lambda h, n, t: 1))
    servicio.ejecutar_ciclo()
    despues = [dict(f) for f in repo.filas]
    assert servicio.ejecutar_ciclo() == {"expiradas": 0, "notificadas": 0}
    assert repo.filas == despues


def test_red_de_seguridad_una_entrada_esperando_con_mesa_libre_y_sin_evento_se_avisa_en_el_ciclo():
    repo = RepoFalso()
    repo.agregar(time(13, 0))
    resumen = _servicio(repo, ReservasFalso(libres=lambda h, n, t: 1)).ejecutar_ciclo()
    assert repo.filas[0]["estado"] == "NOTIFICADO" and resumen["notificadas"] == 1


# --- inscribir: duplicado y límite -------------------------------------------------------------------

def test_inscribir_invitado_normaliza_el_contacto_y_devuelve_el_token_una_vez():
    repo = RepoFalso()
    vista = _servicio(repo, ReservasFalso()).inscribir(_datos())
    assert vista["posicion"] == 1 and vista["token_seguimiento"]
    assert repo.filas[0]["cliente_contacto"] == "987654321"
    assert repo.filas[0]["token_hash"] == r.hash_token(vista["token_seguimiento"]) != vista["token_seguimiento"]


def test_el_duplicado_de_la_misma_identidad_sede_fecha_y_hora_se_rechaza():
    repo = RepoFalso()
    servicio = _servicio(repo, ReservasFalso())
    servicio.inscribir(_datos())
    with pytest.raises(r.ErrorListaEspera) as error:
        servicio.inscribir(_datos(cliente_contacto="987-654-321"))   # mismo teléfono con otro formato
    assert (error.value.status_code, error.value.codigo) == (409, "LISTA_ESPERA_DUPLICADA")


def test_el_limite_de_activas_usa_el_parametro_y_cuenta_esperando_y_notificado():
    repo = RepoFalso()
    servicio = _servicio(repo, ReservasFalso())
    for hora in (time(19, 0), time(19, 30), time(20, 0)):
        servicio.inscribir(_datos(hora=hora))
    with pytest.raises(r.ErrorListaEspera) as error:
        servicio.inscribir(_datos(hora=time(20, 30)))
    assert error.value.codigo == "LIMITE_LISTA_ESPERA"
    repo.parametros["lista_espera_max_activas"] = "4"
    servicio.inscribir(_datos(hora=time(20, 30)))
    assert repo.contar_activas(None, "987654321") == 4


def test_el_limite_no_cuenta_las_entradas_terminadas():
    repo = RepoFalso()
    servicio = _servicio(repo, ReservasFalso())
    for hora in (time(19, 0), time(19, 30), time(20, 0)):
        servicio.inscribir(_datos(hora=hora))
    repo.filas[0]["estado"] = "CANCELADA"
    servicio.inscribir(_datos(hora=time(20, 30)))


def test_hay_disponibilidad_se_recalcula_dentro_del_bloqueo():
    repo = RepoFalso()
    with pytest.raises(r.ErrorListaEspera) as error:
        _servicio(repo, ReservasFalso(libres=lambda h, n, t: 1)).inscribir(_datos())
    assert error.value.codigo == "HAY_DISPONIBILIDAD" and repo.bloqueos == [1] and not repo.filas


def test_sin_mesa_adecuada_422():
    with pytest.raises(r.ErrorListaEspera) as error:
        _servicio(RepoFalso(), ReservasFalso(hay_mesa=False)).inscribir(_datos())
    assert (error.value.status_code, error.value.codigo) == (422, "SIN_MESA_ADECUADA")


def test_sede_inactiva_e_inexistente():
    repo = RepoFalso()
    repo.sede = {"id": 1, "activa": False}
    with pytest.raises(r.ErrorListaEspera) as inactiva:
        _servicio(repo, ReservasFalso()).inscribir(_datos())
    assert (inactiva.value.status_code, inactiva.value.codigo) == (409, "SEDE_INACTIVA")
    with pytest.raises(r.ErrorListaEspera) as inexistente:
        _servicio(repo, ReservasFalso()).inscribir(_datos(sede_id=99))
    assert inexistente.value.status_code == 404


def test_registrado_usa_su_perfil_y_no_recibe_token():
    repo = RepoFalso()
    vista = _servicio(repo, ReservasFalso()).inscribir(_datos(cliente_nombre=None, cliente_contacto=None), usuario_id=5)
    assert "token_seguimiento" not in vista and repo.filas[0]["usuario_id"] == 5 and repo.filas[0]["token_hash"] is None


# --- cancelar y conversión ---------------------------------------------------------------------------

def test_cancelar_exige_ser_el_dueno_y_da_404_uniforme():
    repo = RepoFalso()
    servicio = _servicio(repo, ReservasFalso())
    vista = servicio.inscribir(_datos())
    entrada_id, token = vista["id"], vista["token_seguimiento"]
    for credencial in (None, CredencialEntrada(token="otro"), CredencialEntrada(usuario_id=9)):
        with pytest.raises(r.ErrorListaEspera) as error:
            servicio.cancelar(entrada_id, credencial)
        assert (error.value.status_code, error.value.codigo) == (404, "LISTA_ESPERA_NO_ENCONTRADA")
    with pytest.raises(r.ErrorListaEspera) as inexistente:
        servicio.cancelar(999, CredencialEntrada(token=token))
    assert inexistente.value.mensaje == error.value.mensaje
    assert servicio.cancelar(entrada_id, CredencialEntrada(token=token)) == {"id": entrada_id, "estado": "CANCELADA"}


def test_solo_se_cancela_desde_esperando_o_notificado():
    repo = RepoFalso()
    servicio = _servicio(repo, ReservasFalso())
    vista = servicio.inscribir(_datos())
    repo.filas[0]["estado"] = "CONVERTIDA"
    with pytest.raises(r.ErrorListaEspera) as error:
        servicio.cancelar(vista["id"], CredencialEntrada(token=vista["token_seguimiento"]))
    assert error.value.status_code == 422


def test_cancelar_una_notificada_libera_el_turno_para_la_siguiente():
    repo = RepoFalso()
    repo.agregar(time(13, 0), estado="NOTIFICADO", notificado_at=AHORA, id_=1)
    repo.filas[0]["usuario_id"] = 5
    repo.agregar(time(13, 0), id_=2)
    _servicio(repo, ReservasFalso(libres=lambda h, n, t: 1)).cancelar(1, CredencialEntrada(usuario_id=5))
    assert repo.estado_de(1) == "CANCELADA" and repo.estado_de(2) == "NOTIFICADO"


def test_convertida_misma_identidad_y_franja_solapada():
    repo = RepoFalso()
    repo.agregar(time(19, 0), estado="NOTIFICADO", notificado_at=AHORA, id_=1, contacto="987654321")
    repo.agregar(time(19, 0), estado="NOTIFICADO", notificado_at=AHORA, id_=2, contacto="900000000")
    servicio = _servicio(repo, ReservasFalso())
    avisos = servicio.convertir_en_transaccion(
        sede_id=1, fecha=DIA, hora=time(19, 30), usuario_id=None, contacto="987 654 321", bloqueo_min=120
    )
    assert repo.estado_de(1) == "CONVERTIDA" and repo.estado_de(2) == "NOTIFICADO"
    assert [a["datos"]["estado"] for a in avisos] == ["CONVERTIDA"]


def test_no_se_convierte_si_la_reserva_cae_en_otra_franja():
    repo = RepoFalso()
    repo.agregar(time(13, 0), estado="NOTIFICADO", notificado_at=AHORA, id_=1, contacto="987654321")
    avisos = _servicio(repo, ReservasFalso()).convertir_en_transaccion(
        sede_id=1, fecha=DIA, hora=time(20, 0), usuario_id=None, contacto="987654321", bloqueo_min=120
    )
    assert avisos == [] and repo.estado_de(1) == "NOTIFICADO"


def test_convertida_del_registrado_por_usuario_id():
    repo = RepoFalso()
    repo.agregar(time(19, 0), estado="NOTIFICADO", notificado_at=AHORA, id_=1, usuario_id=5)
    _servicio(repo, ReservasFalso()).convertir_en_transaccion(
        sede_id=1, fecha=DIA, hora=time(19, 0), usuario_id=5, contacto=None, bloqueo_min=120
    )
    assert repo.estado_de(1) == "CONVERTIDA"
