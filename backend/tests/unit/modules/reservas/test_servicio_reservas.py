"""Casos de uso de Reservas con un repositorio falso, sin Flask ni BD."""
from contextlib import nullcontext
from datetime import date, datetime, time, timedelta

import pytest

from app.modules.reservas.application.service import ServicioReservas
from app.modules.reservas.domain.acceso import (
    CredencialReserva,
    autoriza_acceso,
    hash_token_reserva,
    token_reserva_valido,
    vista_publica,
)
from app.modules.reservas.domain.reglas import ErrorReglaReserva, se_solapan


class RepositorioReservasFalso:
    def __init__(self) -> None:
        self.mesas = [
            {"id": 1, "sede_id": 1, "numero": 1, "capacidad": 4, "tipo_ocasion": "familiar", "activo": True},
            {"id": 2, "sede_id": 1, "numero": 2, "capacidad": 8, "tipo_ocasion": "familiar", "activo": True},
        ]
        self.reservas = []
        self.parametros = {
            "bloqueo_reserva_horas": "2",
            "cancelacion_min_horas": "1",
            "horario_apertura": "12:00",
            "horario_cierre": "22:00",
        }
        self.bloqueo_mesas = False
        self.bloqueo_reservas = False

    def transaccion(self):
        return nullcontext()

    def obtener_parametro(self, clave, defecto):
        return self.parametros.get(clave, defecto)

    def sede_activa(self, sede_id):
        return sede_id == 1

    def horario_sede(self, sede_id):
        if sede_id != 1:
            return None
        def _hora(clave):
            h, m = self.parametros[clave].split(":")
            return time(int(h), int(m))
        return _hora("horario_apertura"), _hora("horario_cierre")

    def listar_mesas(self, solo_activas=True, sede_id=None):
        return [
            mesa.copy()
            for mesa in self.mesas
            if (not solo_activas or mesa["activo"])
            and (sede_id is None or mesa["sede_id"] == sede_id)
        ]

    def obtener_mesa(self, mesa_id, sede_id=None):
        return next(
            (
                mesa.copy()
                for mesa in self.mesas
                if mesa["id"] == mesa_id and (sede_id is None or mesa["sede_id"] == sede_id)
            ),
            None,
        )

    def mesa_en_uso(self, mesa_id):
        return False

    def reservas_futuras_de_mesa(self, mesa_id, desde):
        return []

    def existe_numero_mesa(self, numero, sede_id, excluir_id=None):
        return any(
            m["numero"] == numero and m["sede_id"] == sede_id and m["id"] != excluir_id
            for m in self.mesas
        )

    def crear_mesa(self, datos, sede_id):
        mesa = {"id": len(self.mesas) + 1, "sede_id": sede_id, "activo": True, **datos}
        self.mesas.append(mesa)
        return mesa.copy()

    def actualizar_mesa(self, mesa_id, datos, sede_id=None):
        mesa = next(
            (m for m in self.mesas if m["id"] == mesa_id and (sede_id is None or m["sede_id"] == sede_id)),
            None,
        )
        if mesa is None:
            return None
        mesa.update(datos)
        return mesa.copy()

    def cambiar_estado_mesa(self, mesa_id, activo, sede_id=None):
        mesa = next(
            (m for m in self.mesas if m["id"] == mesa_id and (sede_id is None or m["sede_id"] == sede_id)),
            None,
        )
        if mesa is None:
            return False
        mesa["activo"] = activo
        return True

    def listar_mesas_candidatas(self, sede_id, tipo_ocasion, capacidad_minima, *, bloquear=False):
        self.bloqueo_mesas = self.bloqueo_mesas or bloquear
        return [
            mesa.copy()
            for mesa in sorted(self.mesas, key=lambda item: (item["capacidad"], item["id"]))
            if mesa["activo"]
            and mesa["sede_id"] == sede_id
            and mesa["tipo_ocasion"] == tipo_ocasion
            and mesa["capacidad"] >= capacidad_minima
        ]

    def listar_reservas_activas(self, mesa_id, sede_id, fecha, *, bloquear=False):
        self.bloqueo_reservas = self.bloqueo_reservas or bloquear
        return [
            reserva.copy()
            for reserva in self.reservas
            if reserva["mesa_id"] == mesa_id
            and reserva["sede_id"] == sede_id
            and reserva["fecha"] == fecha
        ]

    def existe_codigo(self, codigo):
        return any(reserva["codigo_confirmacion"] == codigo for reserva in self.reservas)

    def crear_reserva(self, datos, mesa_id, codigo):
        reserva = {
            "id": len(self.reservas) + 1,
            **datos,
            "mesa_id": mesa_id,
            "codigo_confirmacion": codigo,
            "estado": "pendiente",
        }
        self.reservas.append(reserva)
        mesa = self.obtener_mesa(mesa_id)
        return {
            "id": reserva["id"],
            "codigo_confirmacion": codigo,
            "mesa": {"numero": mesa["numero"]},
            "fecha": reserva["fecha"].isoformat(),
            "hora": str(reserva["hora"]),
            "estado": "pendiente",
        }

    def listar_reservas(self, fecha=None, estado=None, sede_id=None):
        return [
            reserva.copy()
            for reserva in self.reservas
            if (sede_id is None or reserva["sede_id"] == sede_id)
        ]

    def obtener_reserva(self, reserva_id, sede_id=None):
        # Como Reserva.to_dict() real: la fecha viaja en ISO.
        return next(
            (
                {**r, "fecha": r["fecha"].isoformat(), "hora": str(r["hora"])}
                for r in self.reservas
                if r["id"] == reserva_id and (sede_id is None or r["sede_id"] == sede_id)
            ),
            None,
        )

    def obtener_reserva_por_codigo(self, codigo):
        return next((r.copy() for r in self.reservas if r["codigo_confirmacion"] == codigo), None)

    def listar_sin_llegada(self, hasta_fecha):
        return [
            {"id": r["id"], "fecha": r["fecha"], "hora": r["hora"], "estado": r["estado"]}
            for r in self.reservas
            if r["estado"] in ("pendiente", "confirmada") and r["fecha"] <= hasta_fecha
        ]

    def cancelar_no_show(self, reserva_ids):
        canceladas = 0
        for r in self.reservas:
            if r["id"] in reserva_ids and r["estado"] in ("pendiente", "confirmada"):
                r["estado"] = "cancelada"
                canceladas += 1
        return canceladas

    def datos_para_aviso(self, reserva_id):
        r = next((x for x in self.reservas if x["id"] == reserva_id), None)
        if r is None:
            return None
        mesa = self.obtener_mesa(r["mesa_id"])
        return {
            "reserva_id": r["id"], "sede_id": r["sede_id"], "usuario_id": r.get("usuario_id"),
            "estado": r["estado"], "fecha": r["fecha"].isoformat(), "hora": str(r["hora"]),
            "mesa_numero": mesa["numero"] if mesa else None,
        }

    def obtener_perfil_cliente(self, usuario_id):
        return getattr(self, "perfiles", {}).get(usuario_id)

    def listar_reservas_de_usuario(self, usuario_id, pagina, por_pagina):
        propias = sorted(
            (r for r in self.reservas if r.get("usuario_id") == usuario_id),
            key=lambda r: r["id"],
            reverse=True,
        )
        inicio = (pagina - 1) * por_pagina
        return len(propias), [r.copy() for r in propias[inicio:inicio + por_pagina]]

    def actualizar_estado_reserva(self, reserva_id, estado, sede_id=None):
        reserva = next(
            (r for r in self.reservas if r["id"] == reserva_id and (sede_id is None or r["sede_id"] == sede_id)),
            None,
        )
        if reserva is None:
            return None
        reserva["estado"] = estado
        return reserva.copy()


@pytest.fixture
def ahora():
    return datetime(2030, 1, 1, 10, 0)


@pytest.fixture
def repositorio():
    return RepositorioReservasFalso()


@pytest.fixture
def servicio(repositorio, ahora):
    return ServicioReservas(repositorio, reloj=lambda: ahora)


def _datos(ahora):
    return {
        "cliente_nombre": "Ana",
        "cliente_contacto": "999999999",
        "fecha": ahora.date() + timedelta(days=1),
        "hora": time(19, 0),
        "num_personas": 4,
        "tipo_ocasion": "familiar",
        "sede_id": 1,
    }


def test_solapamiento_reconoce_intervalos_cruzados():
    existente = {"fecha": date(2030, 1, 2), "hora": time(19, 0), "estado": "confirmada"}
    assert se_solapan(date(2030, 1, 2), time(20, 0), 2, existente)
    assert not se_solapan(date(2030, 1, 2), time(21, 0), 2, existente)


def test_crear_reserva_bloquea_candidata_y_reservas(servicio, repositorio, ahora):
    resultado = servicio.crear_reserva(_datos(ahora))

    assert resultado["mesa"]["numero"] == 1
    assert repositorio.bloqueo_mesas is True
    assert repositorio.bloqueo_reservas is True


def test_ultima_mesa_ocupada_devuelve_conflicto_y_lista_de_espera(servicio, repositorio, ahora):
    datos = _datos(ahora)
    repositorio.mesas = [repositorio.mesas[0]]
    servicio.crear_reserva(datos)

    with pytest.raises(ErrorReglaReserva) as error:
        servicio.crear_reserva({**datos, "cliente_nombre": "Beto"})

    assert error.value.status_code == 409
    assert error.value.detalles == [{"lista_espera_disponible": True}]


def test_transicion_de_estado_solo_avanza(servicio, repositorio, ahora):
    servicio.crear_reserva(_datos(ahora))
    assert servicio.actualizar_estado_reserva(1, "confirmada")["estado"] == "confirmada"

    with pytest.raises(ErrorReglaReserva) as error:
        servicio.actualizar_estado_reserva(1, "pendiente")

    assert error.value.status_code == 422


def test_cancelacion_respeta_anticipacion_minima(servicio, repositorio, ahora):
    # Desde Clean 6.70 reservar exige 60 min de anticipación (RN-12); para armar este
    # escenario (reserva a 30 min) se baja el parámetro a 1 min. La intención del test
    # no cambia: cancelar con menos de la anticipación de cancelación sigue siendo 422.
    repositorio.parametros["reserva_anticipacion_min"] = "1"
    # Desde Clean 6.71 también se valida el horario de la sede; se abre todo el día
    # para que la reserva de las 10:30 siga siendo válida en este escenario.
    repositorio.parametros.update(horario_apertura="00:00", horario_cierre="23:59")
    datos = _datos(ahora)
    datos["fecha"] = ahora.date()
    datos["hora"] = time(10, 30)
    resultado = servicio.crear_reserva(datos)

    with pytest.raises(ErrorReglaReserva) as error:
        servicio.cancelar_reserva_por_codigo(resultado["codigo_confirmacion"])

    assert error.value.status_code == 422


# --- RN-12 / HU-36 CA4: anticipación mínima de la reserva (Clean 6.70) -------------


def _reserva_hoy(ahora, minutos):
    datos = _datos(ahora)
    inicio = ahora + timedelta(minutes=minutos)
    datos["fecha"], datos["hora"] = inicio.date(), inicio.time()
    return datos


def test_rechaza_reserva_con_menos_de_60_minutos_de_anticipacion(servicio, ahora):
    with pytest.raises(ErrorReglaReserva) as error:
        servicio.crear_reserva(_reserva_hoy(ahora, 59))
    assert error.value.status_code == 400
    assert error.value.campo == "hora"
    assert "60 minutos" in error.value.mensaje


def test_acepta_la_reserva_justo_con_60_minutos(servicio, repositorio, ahora):
    repositorio.parametros.update(horario_apertura="00:00", horario_cierre="23:59")  # solo se prueba la anticipación
    assert servicio.crear_reserva(_reserva_hoy(ahora, 60))["estado"] in ("pendiente", "confirmada")


def test_la_anticipacion_es_configurable(servicio, repositorio, ahora):
    repositorio.parametros["reserva_anticipacion_min"] = "120"
    with pytest.raises(ErrorReglaReserva):
        servicio.crear_reserva(_reserva_hoy(ahora, 90))
    assert servicio.crear_reserva(_reserva_hoy(ahora, 120))


@pytest.mark.parametrize("valor", ["", "abc", "0", "-5"])
def test_un_parametro_invalido_usa_60_minutos(servicio, repositorio, ahora, valor):
    repositorio.parametros.update(horario_apertura="00:00", horario_cierre="23:59")  # solo se prueba la anticipación
    repositorio.parametros["reserva_anticipacion_min"] = valor
    with pytest.raises(ErrorReglaReserva):
        servicio.crear_reserva(_reserva_hoy(ahora, 30))
    assert servicio.crear_reserva(_reserva_hoy(ahora, 60))


def test_disponibilidad_no_sugiere_horarios_sin_anticipacion(servicio, ahora):
    # ahora = 10:00; horario 12:00-22:00; con 60 min el primer horario válido sería 12:00.
    hoy = servicio.consultar_disponibilidad(1, ahora.date(), "familiar", 4)
    assert hoy["horarios_sugeridos"][0] == "12:00"
    tarde = ServicioReservas(servicio._repositorio, reloj=lambda: ahora.replace(hour=13, minute=10))
    sugeridos = tarde.consultar_disponibilidad(1, ahora.date(), "familiar", 4)["horarios_sugeridos"]
    assert "14:00" not in sugeridos and "14:30" in sugeridos


def test_disponibilidad_de_una_hora_sin_anticipacion_es_falsa(servicio, ahora):
    assert servicio.consultar_disponibilidad(1, ahora.date(), "familiar", 4, time(10, 30)) == {"disponible": False}
    assert servicio.consultar_disponibilidad(1, ahora.date(), "familiar", 4, time(12, 0)) == {"disponible": True}


# --- RN-12 / HU-36 CA4: horario de atención de la sede (Clean 6.71) ----------------


def _a_las(ahora, hora):
    datos = _datos(ahora)
    datos["hora"] = hora
    return datos


@pytest.mark.parametrize("hora", [time(11, 59), time(22, 1), time(3, 0)])
def test_rechaza_reserva_fuera_del_horario_de_la_sede(servicio, ahora, hora):
    with pytest.raises(ErrorReglaReserva) as error:
        servicio.crear_reserva(_a_las(ahora, hora))
    assert error.value.status_code == 400 and error.value.campo == "hora"
    assert "12:00 p. m. a 10:00 p. m." in error.value.mensaje


@pytest.mark.parametrize("hora", [time(12, 0), time(19, 0), time(22, 0)])
def test_acepta_los_limites_y_el_interior_del_horario(servicio, ahora, hora):
    assert servicio.crear_reserva(_a_las(ahora, hora))


def test_horario_que_cruza_la_medianoche(servicio, repositorio, ahora):
    repositorio.parametros["horario_apertura"] = "18:00"
    repositorio.parametros["horario_cierre"] = "02:00"
    assert servicio.crear_reserva(_a_las(ahora, time(1, 0)))
    with pytest.raises(ErrorReglaReserva):
        servicio.crear_reserva(_a_las(ahora, time(10, 0)))


def test_una_hora_fuera_del_horario_no_esta_disponible(servicio, ahora):
    assert servicio.consultar_disponibilidad(1, ahora.date() + timedelta(days=1), "familiar", 4, time(23, 0)) == {"disponible": False}


def test_las_sugerencias_respetan_el_horario_de_la_sede(servicio, repositorio, ahora):
    repositorio.parametros["horario_apertura"] = "13:00"
    repositorio.parametros["horario_cierre"] = "15:00"
    manana = ahora.date() + timedelta(days=1)
    assert servicio.consultar_disponibilidad(1, manana, "familiar", 4)["horarios_sugeridos"] == ["13:00", "13:30", "14:00", "14:30", "15:00"]


# --- Reservas de invitado y de cliente registrado (Clean 6.74, D1-A) ----------------

NO_ENCONTRADA = "Código de confirmación no encontrado."


def _reserva_lejana(ahora, **cambios):
    """Reserva para dentro de 5 días (cancelable) en un horario válido."""
    datos = _datos(ahora)
    datos["fecha"] = ahora.date() + timedelta(days=5)
    datos.update(cambios)
    return datos


def _antigua(repositorio, ahora, codigo="POLL-ANTIGU"):
    """Reserva anterior a Clean 6.73: sin usuario ni token."""
    repositorio.reservas.append({
        "id": 900, "cliente_nombre": "Antiguo", "cliente_contacto": "999000111",
        "fecha": ahora.date() + timedelta(days=5), "hora": time(19, 0), "num_personas": 2,
        "tipo_ocasion": "familiar", "sede_id": 1, "mesa_id": 1, "estado": "confirmada",
        "codigo_confirmacion": codigo,
    })
    return codigo


def test_el_invitado_recibe_un_token_una_sola_vez_y_solo_se_guarda_su_hash(servicio, repositorio, ahora):
    creada = servicio.crear_reserva(_reserva_lejana(ahora), emitir_token=True)
    token = creada["token_seguimiento"]
    guardada = repositorio.reservas[-1]
    assert len(token) >= 43  # 32 bytes en base64 url-safe
    assert guardada["seguimiento_token_hash"] == hash_token_reserva(token)
    assert token not in str(guardada)
    assert guardada.get("usuario_id") is None


def test_sin_emitir_token_el_comportamiento_anterior_no_cambia(servicio, repositorio, ahora):
    creada = servicio.crear_reserva(_reserva_lejana(ahora))
    assert "token_seguimiento" not in creada
    assert "seguimiento_token_hash" not in repositorio.reservas[-1]


def test_el_registrado_queda_como_dueno_y_no_recibe_token(servicio, repositorio, ahora):
    creada = servicio.crear_reserva(_reserva_lejana(ahora), usuario_id=7, emitir_token=True)
    guardada = repositorio.reservas[-1]
    assert "token_seguimiento" not in creada
    assert guardada["usuario_id"] == 7 and "seguimiento_token_hash" not in guardada


def test_el_registrado_toma_nombre_y_contacto_del_perfil(servicio, repositorio, ahora):
    datos = _reserva_lejana(ahora)
    datos.pop("cliente_nombre"), datos.pop("cliente_contacto")
    servicio.crear_reserva(datos, usuario_id=7, perfil={"nombre": "Marta Quispe", "telefono": "987654321"})
    guardada = repositorio.reservas[-1]
    assert guardada["cliente_nombre"] == "Marta Quispe" and guardada["cliente_contacto"] == "987654321"


def test_lo_enviado_por_el_registrado_prevalece_sobre_el_perfil(servicio, repositorio, ahora):
    servicio.crear_reserva(_reserva_lejana(ahora, cliente_nombre="Para mi mamá"), usuario_id=7,
                           perfil={"nombre": "Marta", "telefono": "987654321"})
    assert repositorio.reservas[-1]["cliente_nombre"] == "Para mi mamá"


def test_el_registrado_sin_telefono_en_el_perfil_recibe_400(servicio, ahora):
    datos = _reserva_lejana(ahora)
    datos.pop("cliente_contacto")
    with pytest.raises(ErrorReglaReserva) as error:
        servicio.crear_reserva(datos, usuario_id=7, perfil={"nombre": "Marta", "telefono": None})
    assert error.value.status_code == 400 and error.value.campo == "cliente_contacto"


def test_el_dueno_registrado_consulta_y_cancela(servicio, repositorio, ahora):
    codigo = servicio.crear_reserva(_reserva_lejana(ahora), usuario_id=7)["codigo_confirmacion"]
    vista = servicio.consultar_reserva(codigo, CredencialReserva(usuario_id=7))
    assert vista["codigo_confirmacion"] == codigo and vista["estado"] == "pendiente"
    assert "usuario_id" not in vista and "seguimiento_token_hash" not in vista
    servicio.cancelar_reserva(codigo, CredencialReserva(usuario_id=7))
    assert repositorio.reservas[-1]["estado"] == "cancelada"


def test_el_invitado_con_su_token_consulta_y_cancela(servicio, repositorio, ahora):
    creada = servicio.crear_reserva(_reserva_lejana(ahora), emitir_token=True)
    credencial = CredencialReserva(token=creada["token_seguimiento"])
    assert servicio.consultar_reserva(creada["codigo_confirmacion"], credencial)["estado"] == "pendiente"
    servicio.cancelar_reserva(creada["codigo_confirmacion"], credencial)
    assert repositorio.reservas[-1]["estado"] == "cancelada"


@pytest.mark.parametrize("credencial", [
    None,
    CredencialReserva(),
    CredencialReserva(token="token-equivocado"),
    CredencialReserva(usuario_id=8),
])
def test_todo_rechazo_es_el_mismo_404_de_un_codigo_inexistente(servicio, repositorio, ahora, credencial):
    creada = servicio.crear_reserva(_reserva_lejana(ahora), emitir_token=True)
    codigo = creada["codigo_confirmacion"]
    with pytest.raises(ErrorReglaReserva) as ajena:
        servicio.consultar_reserva(codigo, credencial)
    with pytest.raises(ErrorReglaReserva) as inexistente:
        servicio.consultar_reserva("POLL-NOEXISTE", credencial)
    assert (ajena.value.status_code, ajena.value.mensaje) == (404, NO_ENCONTRADA)
    assert (inexistente.value.status_code, inexistente.value.mensaje) == (404, NO_ENCONTRADA)
    with pytest.raises(ErrorReglaReserva) as cancelar:
        servicio.cancelar_reserva(codigo, credencial)
    assert (cancelar.value.status_code, cancelar.value.mensaje) == (404, NO_ENCONTRADA)
    assert repositorio.reservas[-1]["estado"] == "pendiente"  # no se canceló


def test_un_invitado_no_accede_a_la_reserva_de_otro_invitado(servicio, ahora):
    primera = servicio.crear_reserva(_reserva_lejana(ahora), emitir_token=True)
    segunda = servicio.crear_reserva(_reserva_lejana(ahora, hora=time(21, 0)), emitir_token=True)
    intruso = CredencialReserva(token=segunda["token_seguimiento"])
    with pytest.raises(ErrorReglaReserva) as error:
        servicio.cancelar_reserva(primera["codigo_confirmacion"], intruso)
    assert error.value.status_code == 404


def test_un_registrado_no_accede_a_la_reserva_de_otro_registrado(servicio, ahora):
    codigo = servicio.crear_reserva(_reserva_lejana(ahora), usuario_id=7)["codigo_confirmacion"]
    with pytest.raises(ErrorReglaReserva) as error:
        servicio.consultar_reserva(codigo, CredencialReserva(usuario_id=8))
    assert error.value.status_code == 404


def test_el_token_de_otra_reserva_no_sirve(servicio, ahora):
    otra = servicio.crear_reserva(_reserva_lejana(ahora, hora=time(21, 0)), emitir_token=True)
    propia = servicio.crear_reserva(_reserva_lejana(ahora), emitir_token=True)
    with pytest.raises(ErrorReglaReserva):
        servicio.consultar_reserva(propia["codigo_confirmacion"], CredencialReserva(token=otra["token_seguimiento"]))


def test_d1a_una_reserva_nueva_de_invitado_no_se_cancela_solo_con_el_codigo(servicio, repositorio, ahora):
    creada = servicio.crear_reserva(_reserva_lejana(ahora), emitir_token=True)
    with pytest.raises(ErrorReglaReserva) as error:
        servicio.cancelar_reserva_por_codigo(creada["codigo_confirmacion"])
    assert (error.value.status_code, error.value.mensaje) == (404, NO_ENCONTRADA)
    assert repositorio.reservas[-1]["estado"] == "pendiente"
    servicio.cancelar_reserva_por_codigo(
        creada["codigo_confirmacion"], CredencialReserva(token=creada["token_seguimiento"])
    )
    assert repositorio.reservas[-1]["estado"] == "cancelada"


def test_d1a_una_reserva_nueva_de_registrado_exige_el_jwt_del_dueno(servicio, repositorio, ahora):
    codigo = servicio.crear_reserva(_reserva_lejana(ahora), usuario_id=7)["codigo_confirmacion"]
    for credencial in (None, CredencialReserva(usuario_id=8), CredencialReserva(token="x")):
        with pytest.raises(ErrorReglaReserva) as error:
            servicio.cancelar_reserva_por_codigo(codigo, credencial)
        assert error.value.status_code == 404
    servicio.cancelar_reserva_por_codigo(codigo, CredencialReserva(usuario_id=7))
    assert repositorio.reservas[-1]["estado"] == "cancelada"


def test_d1a_una_reserva_antigua_se_sigue_cancelando_solo_con_el_codigo(servicio, repositorio, ahora):
    codigo = _antigua(repositorio, ahora)
    servicio.cancelar_reserva_por_codigo(codigo)
    assert repositorio.reservas[-1]["estado"] == "cancelada"


def test_una_reserva_antigua_no_se_consulta_por_las_rutas_nuevas(servicio, repositorio, ahora):
    codigo = _antigua(repositorio, ahora)
    with pytest.raises(ErrorReglaReserva) as error:
        servicio.consultar_reserva(codigo, CredencialReserva(token="lo-que-sea"))
    assert error.value.status_code == 404


def test_la_cancelacion_del_dueno_respeta_la_anticipacion_de_cancelacion(servicio, repositorio, ahora):
    repositorio.parametros["reserva_anticipacion_min"] = "1"
    repositorio.parametros.update(horario_apertura="00:00", horario_cierre="23:59")
    datos = _datos(ahora)
    datos["fecha"], datos["hora"] = ahora.date(), time(10, 30)
    creada = servicio.crear_reserva(datos, emitir_token=True)
    with pytest.raises(ErrorReglaReserva) as error:
        servicio.cancelar_reserva(creada["codigo_confirmacion"], CredencialReserva(token=creada["token_seguimiento"]))
    assert error.value.status_code == 422


def test_mis_reservas_solo_devuelve_las_del_cliente_y_pagina(servicio, ahora):
    for dia in range(3):
        servicio.crear_reserva(_reserva_lejana(ahora, fecha=ahora.date() + timedelta(days=5 + dia)), usuario_id=7)
    servicio.crear_reserva(_reserva_lejana(ahora, hora=time(21, 0)), usuario_id=8)
    servicio.crear_reserva(_reserva_lejana(ahora, hora=time(20, 0)), emitir_token=True)
    primera = servicio.listar_mis_reservas(7, pagina=1, por_pagina=2)
    segunda = servicio.listar_mis_reservas(7, pagina=2, por_pagina=2)
    assert primera["total"] == 3 and len(primera["reservas"]) == 2 and len(segunda["reservas"]) == 1
    assert all("usuario_id" not in r and "seguimiento_token_hash" not in r for r in primera["reservas"])
    assert servicio.listar_mis_reservas(99)["reservas"] == []


# --- reglas puras de acceso ---------------------------------------------------------


def test_token_reserva_valido_compara_el_hash():
    assert token_reserva_valido(hash_token_reserva("abc"), "abc")
    assert not token_reserva_valido(hash_token_reserva("abc"), "abd")
    assert not token_reserva_valido(None, "abc") and not token_reserva_valido("h", None)


def test_autoriza_acceso_exige_coincidencia_de_dueno_o_token():
    reserva = {"usuario_id": 7, "seguimiento_token_hash": None}
    assert autoriza_acceso(reserva, CredencialReserva(usuario_id=7))
    assert not autoriza_acceso(reserva, CredencialReserva(usuario_id=None))
    assert not autoriza_acceso({"usuario_id": None, "seguimiento_token_hash": None}, CredencialReserva())


def test_la_vista_publica_no_expone_datos_internos():
    vista = vista_publica({"id": 1, "codigo_confirmacion": "POLL-1", "usuario_id": 7,
                           "seguimiento_token_hash": "h", "mesa_id": 3, "estado": "pendiente"})
    assert vista == {"id": 1, "codigo_confirmacion": "POLL-1", "estado": "pendiente"}


# --- Eventos de reserva para RF-NOT-04 (Clean 6.76) ------------------------------------


@pytest.fixture
def eventos():
    return []


@pytest.fixture
def servicio_con_eventos(repositorio, ahora, eventos):
    return ServicioReservas(repositorio, reloj=lambda: ahora, publicar=lambda e, d: eventos.append((e, d)))


def _nombres(eventos):
    return [nombre for nombre, _ in eventos]


def test_crear_publica_reserva_creada_sin_datos_personales(servicio_con_eventos, eventos, ahora):
    creada = servicio_con_eventos.crear_reserva(_reserva_lejana(ahora), usuario_id=7, perfil={})
    nombre, datos = eventos[-1]
    assert nombre == "reserva_creada"
    assert datos["reserva_id"] == creada["id"] and datos["usuario_id"] == 7 and datos["sede_id"] == 1
    assert datos["estado"] == "pendiente" and datos["mesa_numero"] == 1
    assert "cliente_nombre" not in datos and "cliente_contacto" not in datos and "codigo_confirmacion" not in datos


def test_el_invitado_se_publica_sin_usuario(servicio_con_eventos, eventos, ahora):
    servicio_con_eventos.crear_reserva(_reserva_lejana(ahora), emitir_token=True)
    assert eventos[-1][1]["usuario_id"] is None


def test_cancelar_por_el_dueno_publica_reserva_cancelada_motivo_cliente(servicio_con_eventos, eventos, ahora):
    creada = servicio_con_eventos.crear_reserva(_reserva_lejana(ahora), emitir_token=True)
    servicio_con_eventos.cancelar_reserva(
        creada["codigo_confirmacion"], CredencialReserva(token=creada["token_seguimiento"])
    )
    nombre, datos = eventos[-1]
    assert nombre == "reserva_cancelada" and datos["motivo"] == "cliente" and datos["estado"] == "cancelada"


def test_un_rechazo_no_publica_ningun_evento(servicio_con_eventos, eventos, ahora):
    creada = servicio_con_eventos.crear_reserva(_reserva_lejana(ahora), emitir_token=True)
    antes = len(eventos)
    with pytest.raises(ErrorReglaReserva):
        servicio_con_eventos.cancelar_reserva(creada["codigo_confirmacion"], CredencialReserva(token="mal"))
    assert len(eventos) == antes


def test_cancelar_por_codigo_de_una_reserva_antigua_tambien_publica(servicio_con_eventos, repositorio, eventos, ahora):
    codigo = _antigua(repositorio, ahora)
    servicio_con_eventos.cancelar_reserva_por_codigo(codigo)
    assert eventos[-1][0] == "reserva_cancelada" and eventos[-1][1]["motivo"] == "cliente"


def test_el_personal_que_cancela_publica_motivo_personal(servicio_con_eventos, eventos, ahora):
    creada = servicio_con_eventos.crear_reserva(_reserva_lejana(ahora))
    servicio_con_eventos.actualizar_estado_reserva(creada["id"], "cancelada", 1)
    assert eventos[-1][0] == "reserva_cancelada" and eventos[-1][1]["motivo"] == "personal"


def test_confirmar_no_publica_cancelacion(servicio_con_eventos, eventos, ahora):
    creada = servicio_con_eventos.crear_reserva(_reserva_lejana(ahora))
    servicio_con_eventos.actualizar_estado_reserva(creada["id"], "confirmada", 1)
    assert "reserva_cancelada" not in _nombres(eventos)


def test_el_no_show_manual_publica_motivo_no_show(servicio_con_eventos, repositorio, eventos, ahora):
    repositorio.parametros.update(horario_apertura="00:00", horario_cierre="23:59", reserva_anticipacion_min="1")
    datos = _datos(ahora)
    datos["fecha"], datos["hora"] = ahora.date(), time(11, 0)
    creada = servicio_con_eventos.crear_reserva(datos)
    servicio_con_eventos.marcar_no_show(creada["id"], 1)
    assert eventos[-1][0] == "reserva_cancelada" and eventos[-1][1]["motivo"] == "no_show"


def test_el_no_show_automatico_publica_solo_las_canceladas(servicio_con_eventos, repositorio, eventos, ahora):
    repositorio.parametros.update(horario_apertura="00:00", horario_cierre="23:59", reserva_anticipacion_min="1")
    datos = _datos(ahora)
    datos["fecha"], datos["hora"] = ahora.date(), time(10, 30)
    servicio_con_eventos.crear_reserva(datos)
    tarde = ServicioReservas(repositorio, reloj=lambda: ahora.replace(hour=11, minute=30),
                             publicar=lambda e, d: eventos.append((e, d)))
    eventos.clear()
    assert tarde.cancelar_no_show_vencidas() == 1
    assert _nombres(eventos) == ["reserva_cancelada"] and eventos[0][1]["motivo"] == "no_show"


# --- HU-38: disponibilidad para la lista de espera ---------------------------------------------------------

@pytest.fixture
def avisos_disponibilidad():
    return []


@pytest.fixture
def servicio_disponibilidad(repositorio, ahora, avisos_disponibilidad):
    return ServicioReservas(
        repositorio, reloj=lambda: ahora, publicar_disponibilidad=lambda datos: avisos_disponibilidad.append(datos)
    )


def test_contar_mesas_disponibles_cuenta_en_vez_de_elegir(servicio, ahora):
    fecha = ahora.date() + timedelta(days=1)
    assert servicio.contar_mesas_disponibles(1, fecha, time(19, 0), 4, "familiar") == 2
    servicio.crear_reserva(_reserva_lejana(ahora, hora=time(19, 0)))
    assert servicio.contar_mesas_disponibles(1, _reserva_lejana(ahora)["fecha"], time(19, 0), 4, "familiar") == 1
    assert servicio.contar_mesas_disponibles(1, fecha, time(19, 0), 6, "familiar") == 1   # solo la de 8 alcanza


def test_contar_mesas_ignora_las_inactivas_y_las_de_otro_tipo(servicio, repositorio, ahora):
    repositorio.mesas[0]["activo"] = False
    fecha = ahora.date() + timedelta(days=1)
    assert servicio.contar_mesas_disponibles(1, fecha, time(19, 0), 4, "familiar") == 1
    assert servicio.contar_mesas_disponibles(1, fecha, time(19, 0), 2, "romantica") == 0


def test_existe_mesa_adecuada_no_depende_de_que_este_libre(servicio, ahora):
    servicio.crear_reserva(_reserva_lejana(ahora))
    servicio.crear_reserva(_reserva_lejana(ahora))
    assert servicio.existe_mesa_adecuada(1, 4, "familiar")
    assert not servicio.existe_mesa_adecuada(1, 20, "familiar")


def test_la_franja_es_el_bloqueo_de_reserva_no_la_duracion_de_atencion(servicio, repositorio):
    assert servicio.bloqueo_minutos() == 120
    repositorio.parametros["bloqueo_reserva_horas"] = "3"
    assert servicio.bloqueo_minutos() == 180


def test_cada_camino_que_libera_disponibilidad_la_avisa(servicio_disponibilidad, repositorio, avisos_disponibilidad, ahora):
    repositorio.parametros.update(horario_apertura="00:00", horario_cierre="23:59", reserva_anticipacion_min="1")
    creada = servicio_disponibilidad.crear_reserva(_reserva_lejana(ahora), emitir_token=True)
    assert avisos_disponibilidad == []                                 # reservar consume disponibilidad: no avisa
    servicio_disponibilidad.cancelar_reserva(creada["codigo_confirmacion"], CredencialReserva(token=creada["token_seguimiento"]))
    assert len(avisos_disponibilidad) == 1 and avisos_disponibilidad[0]["sede_id"] == 1
    otra = servicio_disponibilidad.crear_reserva(_reserva_lejana(ahora))
    servicio_disponibilidad.actualizar_estado_reserva(otra["id"], "cancelada", 1)          # cancelación del personal
    assert len(avisos_disponibilidad) == 2
    manual = _datos(ahora)
    manual["fecha"], manual["hora"] = ahora.date(), time(11, 0)
    hoy = servicio_disponibilidad.crear_reserva(manual)
    servicio_disponibilidad.marcar_no_show(hoy["id"], 1)                                    # No-show manual
    assert len(avisos_disponibilidad) == 3


def test_el_no_show_automatico_avisa(servicio_disponibilidad, repositorio, avisos_disponibilidad, ahora):
    repositorio.parametros.update(horario_apertura="00:00", horario_cierre="23:59", reserva_anticipacion_min="1")
    datos = _datos(ahora)
    datos["fecha"], datos["hora"] = ahora.date(), time(10, 30)
    servicio_disponibilidad.crear_reserva(datos)
    tarde = ServicioReservas(repositorio, reloj=lambda: ahora.replace(hour=11, minute=30),
                             publicar_disponibilidad=lambda d: avisos_disponibilidad.append(d))
    assert tarde.cancelar_no_show_vencidas() == 1
    assert avisos_disponibilidad and avisos_disponibilidad[-1]["fecha"] == ahora.date().isoformat()


def test_los_cambios_de_mesa_que_suben_la_disponibilidad_avisan_para_cualquier_fecha(
    servicio_disponibilidad, repositorio, avisos_disponibilidad
):
    servicio_disponibilidad.crear_mesa({"numero": 9, "capacidad": 4, "tipo_ocasion": "familiar"}, 1)
    servicio_disponibilidad.actualizar_mesa(1, {"capacidad": 10}, 1)
    servicio_disponibilidad.cambiar_estado_mesa(1, True, 1)
    assert [a["fecha"] for a in avisos_disponibilidad] == [None, None, None]
    servicio_disponibilidad.actualizar_mesa(1, {"numero": 5}, 1)          # solo cambia el número: no libera nada
    servicio_disponibilidad.cambiar_estado_mesa(1, False, 1)              # desactivar no aumenta disponibilidad
    assert len(avisos_disponibilidad) == 3


def test_reservar_marca_la_conversion_en_la_misma_transaccion_y_publica_despues(repositorio, ahora):
    llamadas, publicados = [], []

    class Conversion:
        def marcar_convertida(self, **datos):
            llamadas.append(datos)
            return [{"evento": "lista_espera_actualizada", "datos": {"id": 1, "estado": "CONVERTIDA"}}]

    servicio = ServicioReservas(
        repositorio, reloj=lambda: ahora, publicar=lambda e, d: publicados.append((e, d)), conversion=Conversion()
    )
    servicio.crear_reserva(_reserva_lejana(ahora), usuario_id=7, perfil={})
    assert llamadas[0]["usuario_id"] == 7 and llamadas[0]["sede_id"] == 1 and llamadas[0]["bloqueo_min"] == 120
    assert [n for n, _ in publicados] == ["lista_espera_actualizada", "reserva_creada"]


# --- Gestión de mesas: reglas de desactivación y capacidad ---------------------------------------------------------
def _servicio_mesas(en_uso=False, futuras=()):
    repositorio = RepositorioReservasFalso()
    repositorio.mesa_en_uso = lambda mesa_id: en_uso
    repositorio.reservas_futuras_de_mesa = lambda mesa_id, desde: list(futuras)
    auditoria = []
    servicio = ServicioReservas(repositorio, auditoria=lambda *a, **k: auditoria.append(a))
    return servicio, repositorio, auditoria


def _futura():
    from datetime import date, time

    return {"id": 9, "fecha": date(2026, 12, 5), "hora": time(19, 30), "codigo_confirmacion": "RES-ABCD"}


def test_desactivar_mesa_libre_funciona_y_se_audita():
    servicio, repositorio, auditoria = _servicio_mesas()
    servicio.cambiar_estado_mesa(1, False, 1, actor_id=7)
    assert repositorio.mesas[0]["activo"] is False
    assert auditoria[0][2:5] == ("EDITAR", "mesa", 1)


def test_desactivar_con_reserva_futura_se_rechaza_con_la_proxima_en_el_mensaje():
    servicio, repositorio, auditoria = _servicio_mesas(futuras=[_futura()])
    with pytest.raises(ErrorReglaReserva) as error:
        servicio.cambiar_estado_mesa(1, False, 1, actor_id=7)
    assert error.value.status_code == 409 and error.value.codigo == "MESA_CON_RESERVAS"
    assert "RES-ABCD" in error.value.mensaje and "05/12/2026" in error.value.mensaje and "7:30 p. m." in error.value.mensaje
    assert repositorio.mesas[0]["activo"] is True and auditoria == []


def test_desactivar_con_cuenta_abierta_se_rechaza():
    servicio, _, _ = _servicio_mesas(en_uso=True)
    with pytest.raises(ErrorReglaReserva) as error:
        servicio.cambiar_estado_mesa(1, False, 1)
    assert error.value.codigo == "MESA_EN_USO"


def test_reactivar_no_exige_nada_aunque_haya_reservas():
    servicio, repositorio, _ = _servicio_mesas(en_uso=True, futuras=[_futura()])
    repositorio.mesas[0]["activo"] = False
    servicio.cambiar_estado_mesa(1, True, 1)
    assert repositorio.mesas[0]["activo"] is True


def test_reducir_capacidad_con_reserva_futura_se_rechaza_pero_ampliar_o_igualar_no():
    servicio, repositorio, auditoria = _servicio_mesas(futuras=[_futura()])
    with pytest.raises(ErrorReglaReserva) as error:
        servicio.actualizar_mesa(1, {"capacidad": 2}, 1, actor_id=7)
    assert error.value.codigo == "MESA_CON_RESERVAS" and repositorio.mesas[0]["capacidad"] == 4
    assert servicio.actualizar_mesa(1, {"capacidad": 4}, 1)["capacidad"] == 4
    assert servicio.actualizar_mesa(1, {"capacidad": 6}, 1, actor_id=7)["capacidad"] == 6
    assert auditoria[-1][2:5] == ("EDITAR", "mesa", 1)


def test_la_capacidad_fuera_de_rango_se_rechaza_con_mensaje_en_espanol():
    from app.modules.reservas.domain.reglas import CAPACIDAD_MAXIMA_MESA

    servicio, _, _ = _servicio_mesas()
    for invalida in (0, CAPACIDAD_MAXIMA_MESA + 1):
        with pytest.raises(ErrorReglaReserva) as error:
            servicio.crear_mesa({"numero": 50, "capacidad": invalida, "tipo_ocasion": "familiar"}, 1)
        assert error.value.status_code == 422 and error.value.campo == "capacidad" and "entre 1 y" in error.value.mensaje
    assert servicio.crear_mesa({"numero": 50, "capacidad": CAPACIDAD_MAXIMA_MESA, "tipo_ocasion": "familiar"}, 1)["numero"] == 50


def test_numero_duplicado_en_la_sede_se_rechaza():
    servicio, _, _ = _servicio_mesas()
    with pytest.raises(ErrorReglaReserva) as error:
        servicio.crear_mesa({"numero": 1, "capacidad": 4, "tipo_ocasion": "familiar"}, 1)
    assert error.value.status_code == 409 and error.value.campo == "numero"
