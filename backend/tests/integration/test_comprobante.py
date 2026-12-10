"""Comprobante digital de pago (HU-29, RF-PAG-05, RF-NOT-03): numeración, JSON/PDF, acceso y correo."""
import email
import time
from datetime import datetime, timedelta

import pytest

from app import sockets
from app.core.domain.tiempo import ahora_columna
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.modules.pagos.application.comprobante import AdjuntoCorreo, ErrorEnvioCorreo
from app.modules.pagos.comprobante_bootstrap import crear_servicio_comprobantes
from app.modules.pagos.domain.comprobante import LEYENDA_CONSTANCIA
from app.modules.pagos.infrastructure.cola import EncoladorRq
from app.modules.pagos.infrastructure.correo import EnviadorCorreoArchivo, EnviadorCorreoSmtp
from app.services import pago_service

FIRMA = {"x-signature": "ts=1704908010,v1=firma_de_prueba", "x-request-id": "req-1"}


def _pago(session, pedido_id, *, estado="CONFIRMADO", canal="ONLINE", mp="mp_c1", numero=None, metodo="TARJETA", confirmado_at=None):
    pago = Pago(
        pedido_id=pedido_id, metodo=metodo, canal=canal, monto=38.50, estado=estado,
        mp_payment_id=None if canal == "PRESENCIAL" else mp, comprobante_numero=numero,
        cuenta_id=1 if canal == "PRESENCIAL" else None,
        confirmado_at=confirmado_at or (ahora_columna() if estado in ("CONFIRMADO", "REEMBOLSADO") else None),
    )
    session.add(pago)
    session.commit()
    return pago.id


def _webhook_confirma(client, monkeypatch, payment_id="mp_wh"):
    pasarela = client.application.extensions["pasarela_pago"]
    monkeypatch.setattr(pasarela, "verificar_webhook", lambda **kw: True)
    monkeypatch.setattr(
        pasarela, "consultar_pago",
        lambda pid: {"encontrado": True, "exitoso": True, "id": pid, "codigo_error": None},
    )
    monkeypatch.setattr(sockets.socketio, "emit", lambda *a, **k: None)
    return client.post(
        "/api/webhooks/mercadopago",
        json={"id": f"evt_{payment_id}", "type": "payment", "data": {"id": payment_id}},
        headers=FIRMA,
    )


def _seg(pedido):
    return {"X-Seguimiento-Token": pedido.token_seguimiento}


# --------------------------------------------------------------------------------- numeración
class TestNumeracion:
    def test_webhook_asigna_el_numero_al_confirmar(self, client, session, pedido_pedidos, monkeypatch):
        pago_id = _pago(session, pedido_pedidos.id, estado="PENDIENTE", mp="mp_wh")
        assert _webhook_confirma(client, monkeypatch).status_code == 200
        with client.application.app_context():
            pago = session.get(Pago, pago_id)
            assert pago.comprobante_numero == f"RA-{pago.confirmado_at.year}-{pago_id:08d}"

    def test_conciliacion_asigna_el_numero(self, app, session, pedido_pedidos, monkeypatch):
        pago = Pago(
            pedido_id=pedido_pedidos.id, metodo="TARJETA", monto=38.50, estado="PENDIENTE",
            mp_payment_id="mp_conc", created_at=ahora_columna() - timedelta(minutes=6),
        )
        session.add(pago)
        session.commit()
        pago_id = pago.id
        monkeypatch.setattr(
            app.extensions["pasarela_pago"], "consultar_pago",
            lambda pid: {"encontrado": True, "exitoso": True, "id": pid},
        )
        assert pago_service.conciliar_pagos_pendientes()["confirmados"] == 1
        assert session.get(Pago, pago_id).comprobante_numero == f"RA-{ahora_columna().year}-{pago_id:08d}"

    def test_asignacion_perezosa_para_un_pago_anterior_al_paso(self, client, session, pedido_pedidos):
        pago_id = _pago(session, pedido_pedidos.id, numero=None)
        respuesta = client.get(f"/api/pedidos/{pedido_pedidos.id}/comprobante", headers=_seg(pedido_pedidos))
        assert respuesta.status_code == 200
        numero = respuesta.get_json()["numero"]
        assert numero == f"RA-{ahora_columna().year}-{pago_id:08d}"
        session.expire_all()
        assert session.get(Pago, pago_id).comprobante_numero == numero
        # Idempotente: pedirlo otra vez no cambia el número.
        otra = client.get(f"/api/pedidos/{pedido_pedidos.id}/comprobante", headers=_seg(pedido_pedidos))
        assert otra.get_json()["numero"] == numero

    def test_dos_peticiones_simultaneas_dan_el_mismo_numero_sin_error_de_unicidad(
        self, app, session, pedido_pedidos, monkeypatch
    ):
        pago_id = _pago(session, pedido_pedidos.id, numero=None)
        servicio = crear_servicio_comprobantes()
        repo = servicio.repositorio
        original = repo.datos_del_pago
        # La «segunda petición» leyó el pago antes de que la primera asignara el número.
        primera = servicio.obtener(pedido_pedidos.id, _cred_invitado(pedido_pedidos))
        monkeypatch.setattr(repo, "datos_del_pago", lambda pid: {**original(pid), "numero": None})
        segunda = servicio.obtener(pedido_pedidos.id, _cred_invitado(pedido_pedidos))
        assert primera.numero == segunda.numero == f"RA-{ahora_columna().year}-{pago_id:08d}"


def _cred_invitado(pedido):
    from app.modules.pagos.application.comprobante import CredencialesPedido

    return CredencialesPedido(token_seguimiento=pedido.token_seguimiento)


# --------------------------------------------------------------------------------- acceso
class TestAcceso:
    def test_invitado_con_token_ve_json_y_pdf(self, client, session, pedido_pedidos):
        _pago(session, pedido_pedidos.id)
        j = client.get(f"/api/pedidos/{pedido_pedidos.id}/comprobante", headers=_seg(pedido_pedidos))
        assert j.status_code == 200
        datos = j.get_json()
        assert datos["estado"] == "CONFIRMADO" and datos["leyenda"] == LEYENDA_CONSTANCIA
        assert datos["total"] == 38.5 and datos["lineas"][0]["cantidad"] == 1
        assert datos["pedido_codigo"] == pedido_pedidos.codigo and datos["sede"]["nombre"]
        p = client.get(f"/api/pedidos/{pedido_pedidos.id}/comprobante.pdf", headers=_seg(pedido_pedidos))
        assert p.status_code == 200 and p.mimetype == "application/pdf"
        assert p.data.startswith(b"%PDF")
        assert datos["numero"] in p.headers["Content-Disposition"]

    def test_dueno_con_jwt(self, client, session, pedido_pedidos_cliente, token_cliente):
        _pago(session, pedido_pedidos_cliente.id)
        assert client.get(f"/api/pedidos/{pedido_pedidos_cliente.id}/comprobante", headers=token_cliente).status_code == 200
        assert client.get(f"/api/pedidos/{pedido_pedidos_cliente.id}/comprobante.pdf", headers=token_cliente).status_code == 200

    def test_staff_de_la_sede_y_super_admin(self, client, session, pedido_pedidos, token_recepcionista, token_admin):
        _pago(session, pedido_pedidos.id)
        for cabeceras in (token_recepcionista, token_admin):
            assert client.get(f"/api/pedidos/{pedido_pedidos.id}/comprobante", headers=cabeceras).status_code == 200
            assert client.get(f"/api/pedidos/{pedido_pedidos.id}/comprobante.pdf", headers=cabeceras).status_code == 200

    def _respuestas_404(self, client, pedido_id, cabeceras):
        j = client.get(f"/api/pedidos/{pedido_id}/comprobante", headers=cabeceras)
        p = client.get(f"/api/pedidos/{pedido_id}/comprobante.pdf", headers=cabeceras)
        assert j.status_code == p.status_code == 404
        return j.get_json()

    def test_404_uniforme_para_todo_lo_que_no_se_puede_ver(
        self, client, session, pedido_pedidos, pedido_pedidos_cliente, token_cliente2, token_admin_sede2,
        token_cocina, mesa_familiar,
    ):
        _pago(session, pedido_pedidos.id, mp="mp_a")
        _pago(session, pedido_pedidos_cliente.id, mp="mp_b")
        cuerpos = [
            # ajeno: otro cliente
            self._respuestas_404(client, pedido_pedidos_cliente.id, token_cliente2),
            # staff de otra sede
            self._respuestas_404(client, pedido_pedidos.id, token_admin_sede2),
            # COCINA de la propia sede: no ve comprobantes
            self._respuestas_404(client, pedido_pedidos.id, token_cocina),
            # invitado sin token / con token inválido
            self._respuestas_404(client, pedido_pedidos.id, {}),
            self._respuestas_404(client, pedido_pedidos.id, {"X-Seguimiento-Token": "invalido"}),
            # inexistente
            self._respuestas_404(client, 999999, {}),
        ]
        assert all(c == cuerpos[0] for c in cuerpos)

    def test_404_si_no_hay_pago_online_confirmado(self, client, session, pedido_pedidos, mesa_familiar, sede_demo):
        # sin pago
        assert client.get(f"/api/pedidos/{pedido_pedidos.id}/comprobante", headers=_seg(pedido_pedidos)).status_code == 404
        # pendiente y fallido
        _pago(session, pedido_pedidos.id, estado="PENDIENTE", mp="mp_p")
        _pago(session, pedido_pedidos.id, estado="FALLIDO", mp="mp_f")
        assert client.get(f"/api/pedidos/{pedido_pedidos.id}/comprobante", headers=_seg(pedido_pedidos)).status_code == 404
        # solo pago presencial
        _pago(session, pedido_pedidos.id, canal="PRESENCIAL", metodo="EFECTIVO")
        assert client.get(f"/api/pedidos/{pedido_pedidos.id}/comprobante", headers=_seg(pedido_pedidos)).status_code == 404

    def test_404_para_un_pedido_en_mesa(self, client, session, pedido_pedidos, mesa_familiar):
        pedido = session.get(Pedido, pedido_pedidos.id)
        pedido.modalidad, pedido.mesa_id = "EN_MESA", mesa_familiar.id
        session.commit()
        _pago(session, pedido_pedidos.id)  # aunque hubiera un pago ONLINE confirmado, EN_MESA nunca tiene comprobante
        assert client.get(f"/api/pedidos/{pedido_pedidos.id}/comprobante", headers=_seg(pedido_pedidos)).status_code == 404

    def test_pago_reembolsado_sigue_visible_con_la_leyenda_y_la_fecha(self, client, session, pedido_pedidos):
        pago_id = _pago(session, pedido_pedidos.id)
        pago = session.get(Pago, pago_id)
        pago.estado, pago.reembolsado_at = "REEMBOLSADO", datetime(2026, 11, 9, 9, 0)
        session.commit()
        datos = client.get(f"/api/pedidos/{pedido_pedidos.id}/comprobante", headers=_seg(pedido_pedidos)).get_json()
        assert datos["estado"] == "REEMBOLSADO" and datos["etiqueta_reembolso"] == "REEMBOLSADO"
        assert datos["fecha_reembolso"] == "2026-11-09T09:00:00"
        assert client.get(f"/api/pedidos/{pedido_pedidos.id}/comprobante.pdf", headers=_seg(pedido_pedidos)).data.startswith(b"%PDF")

    def test_con_un_intento_fallido_y_luego_confirmado_usa_el_confirmado(self, client, session, pedido_pedidos):
        _pago(session, pedido_pedidos.id, estado="FALLIDO", mp="mp_f")
        confirmado = _pago(session, pedido_pedidos.id, mp="mp_ok")
        datos = client.get(f"/api/pedidos/{pedido_pedidos.id}/comprobante", headers=_seg(pedido_pedidos)).get_json()
        assert datos["numero"].endswith(f"{confirmado:08d}")


# --------------------------------------------------------------------------------- correo
@pytest.fixture
def enviador(client):
    return client.application.extensions.get("enviador_correo") or crear_servicio_comprobantes().enviador


def _enviar(pago_id):
    return crear_servicio_comprobantes().enviar_por_correo(pago_id)


class TestCorreoMemoria:
    def test_invitado_recibe_el_comprobante_una_vez_con_el_pdf(self, client, session, pedido_pedidos, enviador):
        pago_id = _pago(session, pedido_pedidos.id)
        assert _enviar(pago_id) == "enviado"
        assert len(enviador.enviados) == 1
        correo = enviador.enviados[0]
        assert correo["destinatario"] == "invitado@prueba.com"
        assert "Raíz Andina" in correo["asunto"] and LEYENDA_CONSTANCIA in correo["cuerpo"]
        assert isinstance(correo["adjunto"], AdjuntoCorreo) and correo["adjunto"].contenido.startswith(b"%PDF")
        assert correo["adjunto"].nombre.startswith("comprobante-RA-")
        # No se reenvía: la marca ya está puesta.
        assert _enviar(pago_id).startswith("omitido: ya enviado")
        assert len(enviador.enviados) == 1
        session.expire_all()
        assert session.get(Pago, pago_id).comprobante_enviado_at is not None

    def test_cliente_registrado_con_correo(self, client, session, pedido_pedidos_cliente, enviador):
        pago_id = _pago(session, pedido_pedidos_cliente.id)
        assert _enviar(pago_id) == "enviado"
        assert enviador.enviados[0]["destinatario"] == "cliente@prueba.com"

    def test_registrado_sin_correo_no_envia(self, client, session, pedido_pedidos_cliente, usuario_cliente, enviador):
        from app.models.usuario import Usuario

        session.get(Usuario, usuario_cliente.id).email = ""
        session.commit()
        pago_id = _pago(session, pedido_pedidos_cliente.id)
        assert _enviar(pago_id) == "omitido: el pedido no tiene correo"
        assert enviador.enviados == []

    @pytest.mark.parametrize("estado", ["CONFIRMADO", "REEMBOLSADO"])
    def test_takeaway_del_mozo_omite_su_correo(
        self, client, session, pedido_pedidos, enviador, token_mozo, estado
    ):
        from app.models.usuario import Usuario

        pedido = session.get(Pedido, pedido_pedidos.id)
        pedido.usuario_id = Usuario.query.filter_by(email="mozo1@prueba.com").one().id
        pedido.modalidad = "RECOJO"
        pedido.invitado_email = None
        session.commit()

        pago_id = _pago(session, pedido.id, estado=estado)
        servicio = crear_servicio_comprobantes()
        enviar = servicio.enviar_por_correo if estado == "CONFIRMADO" else servicio.enviar_correo_reembolso
        assert enviar(pago_id) == "omitido: el pedido no tiene correo"
        assert enviador.enviados == []

    def test_pago_presencial_no_envia(self, client, session, pedido_pedidos, enviador):
        pago_id = _pago(session, pedido_pedidos.id, canal="PRESENCIAL", metodo="EFECTIVO")
        assert _enviar(pago_id).startswith("omitido")
        assert enviador.enviados == []

    def test_pedido_en_mesa_no_envia(self, client, session, pedido_pedidos, mesa_familiar, enviador):
        pedido = session.get(Pedido, pedido_pedidos.id)
        pedido.modalidad, pedido.mesa_id = "EN_MESA", mesa_familiar.id
        session.commit()
        pago_id = _pago(session, pedido_pedidos.id)
        assert _enviar(pago_id).startswith("omitido")
        assert enviador.enviados == []

    def test_pago_no_confirmado_no_envia(self, client, session, pedido_pedidos, enviador):
        pago_id = _pago(session, pedido_pedidos.id, estado="PENDIENTE")
        assert _enviar(pago_id).startswith("omitido")
        assert enviador.enviados == []

    def test_un_fallo_del_envio_no_revierte_el_pago_ni_el_webhook_y_el_reintento_envia_una_sola_vez(
        self, client, session, pedido_pedidos, monkeypatch, enviador
    ):
        pago_id = _pago(session, pedido_pedidos.id, estado="PENDIENTE", mp="mp_wh")
        enviador.fallos_pendientes = 1
        # El webhook solo encola: aunque el proveedor de correo falle, responde 200 y el pago queda CONFIRMADO.
        assert _webhook_confirma(client, monkeypatch).status_code == 200
        session.expire_all()
        assert session.get(Pago, pago_id).estado == "CONFIRMADO"
        assert client.application.extensions["comprobante_encolador"].pendientes == [pago_id]
        # La tarea falla (RQ la reintentaría) y no deja marca ni correo...
        with pytest.raises(ErrorEnvioCorreo):
            _enviar(pago_id)
        session.expire_all()
        assert session.get(Pago, pago_id).comprobante_enviado_at is None and enviador.enviados == []
        # ...y el reintento envía exactamente una vez.
        assert _enviar(pago_id) == "enviado"
        assert _enviar(pago_id).startswith("omitido")
        assert len(enviador.enviados) == 1

    def test_redis_caido_no_retrasa_ni_rompe_la_confirmacion(self, client, session, pedido_pedidos, monkeypatch):
        pago_id = _pago(session, pedido_pedidos.id, estado="PENDIENTE", mp="mp_wh")
        client.application.extensions["comprobante_encolador"] = EncoladorRq("redis://127.0.0.1:1/0", tiempo_espera=0.5)
        inicio = time.monotonic()
        respuesta = _webhook_confirma(client, monkeypatch)
        demora = time.monotonic() - inicio
        assert respuesta.status_code == 200 and respuesta.get_json()["estado"] == "CONFIRMADO"
        assert demora < 5
        session.expire_all()
        assert session.get(Pago, pago_id).estado == "CONFIRMADO"

    def test_el_encolador_de_rq_no_propaga_errores_y_falla_rapido(self):
        inicio = time.monotonic()
        assert EncoladorRq("redis://127.0.0.1:1/0", tiempo_espera=0.5).encolar_envio_comprobante(1) is False
        assert time.monotonic() - inicio < 3


class TestCorreoReembolso:
    """RF-PAG-06: correo de confirmación del reembolso al cliente."""

    def _reembolsado(self, session, pedido_id):
        return _pago(session, pedido_id, estado="REEMBOLSADO", mp="mp_rf")

    def test_envia_la_confirmacion_sin_adjunto_al_correo_del_pedido(self, client, session, pedido_pedidos, enviador):
        pago_id = self._reembolsado(session, pedido_pedidos.id)
        assert crear_servicio_comprobantes().enviar_correo_reembolso(pago_id) == "enviado"
        correo = enviador.enviados[0]
        assert correo["destinatario"] == "invitado@prueba.com" and correo["adjunto"] is None
        assert "Reembolso" in correo["asunto"] and "S/ 38.50" in correo["cuerpo"]

    def test_omite_pagos_no_reembolsados_presenciales_y_sin_correo(
        self, client, session, pedido_pedidos, pedido_pedidos_cliente, usuario_cliente, enviador
    ):
        servicio = crear_servicio_comprobantes()
        assert servicio.enviar_correo_reembolso(_pago(session, pedido_pedidos.id)).startswith("omitido")
        presencial = _pago(session, pedido_pedidos.id, canal="PRESENCIAL", estado="REEMBOLSADO", metodo="EFECTIVO")
        assert servicio.enviar_correo_reembolso(presencial).startswith("omitido")
        from app.models.usuario import Usuario

        session.get(Usuario, usuario_cliente.id).email = ""
        session.commit()
        sin_correo = self._reembolsado(session, pedido_pedidos_cliente.id)
        assert servicio.enviar_correo_reembolso(sin_correo) == "omitido: el pedido no tiene correo"
        assert enviador.enviados == []

    def test_un_fallo_del_proveedor_se_propaga_para_que_rq_reintente(self, client, session, pedido_pedidos, enviador):
        pago_id = self._reembolsado(session, pedido_pedidos.id)
        enviador.fallos_pendientes = 1
        with pytest.raises(ErrorEnvioCorreo):
            crear_servicio_comprobantes().enviar_correo_reembolso(pago_id)
        assert crear_servicio_comprobantes().enviar_correo_reembolso(pago_id) == "enviado"
        assert len(enviador.enviados) == 1

    def test_el_evento_pago_reembolsado_encola_el_correo_y_un_fallo_no_se_propaga(
        self, client, session, pedido_pedidos, monkeypatch
    ):
        from app.core.events import publish

        encolador = client.application.extensions.get("comprobante_encolador") or __import__(
            "app.modules.pagos.comprobante_bootstrap", fromlist=["x"]
        ).obtener_encolador()
        pago_id = self._reembolsado(session, pedido_pedidos.id)
        publish("pago_reembolsado", {"pago_id": pago_id, "pedido_id": pedido_pedidos.id})
        assert encolador.reembolsos == [pago_id]
        monkeypatch.setattr(encolador, "encolar_correo_reembolso", lambda _id: 1 / 0)
        publish("pago_reembolsado", {"pago_id": pago_id})  # no lanza


class TestCorreoArchivoYSmtp:
    def test_archivo_crea_un_eml_legible_con_el_pdf(self, tmp_path):
        EnviadorCorreoArchivo(tmp_path, 10).enviar(
            "cliente@prueba.com", "Tu comprobante RA-2026-00000001", "Hola",
            AdjuntoCorreo("comprobante-RA-2026-00000001.pdf", b"%PDF-1.3 prueba"),
        )
        archivos = list(tmp_path.glob("*.eml"))
        assert len(archivos) == 1
        mensaje = email.message_from_bytes(archivos[0].read_bytes())
        assert mensaje["To"] == "cliente@prueba.com" and "RA-2026-00000001" in mensaje["Subject"]
        adjuntos = [p for p in mensaje.walk() if p.get_content_type() == "application/pdf"]
        assert len(adjuntos) == 1 and adjuntos[0].get_payload(decode=True).startswith(b"%PDF")
        assert adjuntos[0].get_filename() == "comprobante-RA-2026-00000001.pdf"

    def test_archivo_conserva_solo_los_mas_recientes(self, tmp_path):
        enviador = EnviadorCorreoArchivo(tmp_path, 3)
        for i in range(7):
            enviador.enviar(f"c{i}@prueba.com", f"Asunto {i}", "x")
            time.sleep(0.02)
        archivos = sorted(tmp_path.glob("*.eml"))
        assert len(archivos) == 3
        asuntos = sorted(email.message_from_bytes(a.read_bytes())["Subject"] for a in archivos)
        assert asuntos == ["Asunto 4", "Asunto 5", "Asunto 6"]

    def test_smtp_con_un_doble_del_cliente(self):
        llamadas = []

        class SmtpFalso:
            def __init__(self, host, puerto, timeout=None):
                llamadas.append(("conectar", host, puerto))

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def starttls(self, *, context):
                import ssl

                assert context.verify_mode == ssl.CERT_REQUIRED
                assert context.check_hostname
                llamadas.append(("starttls",))

            def login(self, usuario, clave):
                llamadas.append(("login", usuario))

            def send_message(self, mensaje):
                llamadas.append(("enviar", mensaje["To"], mensaje["Subject"]))

        EnviadorCorreoSmtp("localhost", 1025, "u", "p", True, fabrica=SmtpFalso).enviar("a@b.com", "Hola", "cuerpo")
        assert llamadas == [("conectar", "localhost", 1025), ("starttls",), ("login", "u"), ("enviar", "a@b.com", "Hola")]

    def test_smtp_traduce_los_errores_del_proveedor(self):
        class Roto:
            def __init__(self, *a, **k):
                raise ConnectionRefusedError("sin servidor")

        with pytest.raises(ErrorEnvioCorreo):
            EnviadorCorreoSmtp("localhost", 1025, fabrica=Roto).enviar("a@b.com", "Hola", "cuerpo")


# --------------------------------------------------------------------------------- ruta de desarrollo
class TestConfirmarPagoDev:
    def test_crea_un_pago_online_confirmado_con_numero(self, client, session, pedido_pedidos):
        assert client.post(f"/api/dev/pedidos/{pedido_pedidos.id}/confirmar-pago").status_code == 200
        pagos = session.query(Pago).filter_by(pedido_id=pedido_pedidos.id).all()
        assert len(pagos) == 1
        pago = pagos[0]
        assert (pago.canal, pago.estado) == ("ONLINE", "CONFIRMADO")
        assert pago.mp_payment_id.startswith("dev-")
        assert pago.comprobante_numero == f"RA-{pago.confirmado_at.year}-{pago.id:08d}"
        assert session.get(Pedido, pedido_pedidos.id).estado_pago == "CONFIRMADO"
        assert client.application.extensions["comprobante_encolador"].pendientes == [pago.id]
        assert client.get(f"/api/pedidos/{pedido_pedidos.id}/comprobante", headers=_seg(pedido_pedidos)).status_code == 200

    def test_no_duplica_si_el_pedido_ya_tiene_un_pago(self, client, session, pedido_pedidos):
        client.post(f"/api/dev/pedidos/{pedido_pedidos.id}/confirmar-pago")
        client.post(f"/api/dev/pedidos/{pedido_pedidos.id}/confirmar-pago")
        assert session.query(Pago).filter_by(pedido_id=pedido_pedidos.id).count() == 1

    def test_respeta_un_pago_existente(self, client, session, pedido_pedidos):
        _pago(session, pedido_pedidos.id, estado="PENDIENTE", mp="mp_real")
        client.post(f"/api/dev/pedidos/{pedido_pedidos.id}/confirmar-pago")
        assert session.query(Pago).filter_by(pedido_id=pedido_pedidos.id).count() == 1

    def test_la_ruta_no_existe_en_produccion(self, monkeypatch):
        from app import create_app
        from tests.config_produccion import configurar_produccion_de_prueba

        configurar_produccion_de_prueba(monkeypatch)
        produccion = create_app("production")
        rutas = {regla.rule for regla in produccion.url_map.iter_rules()}
        assert "/api/dev/pedidos/<int:pedido_id>/confirmar-pago" not in rutas
        assert produccion.test_client().post("/api/dev/pedidos/1/confirmar-pago").status_code == 404
