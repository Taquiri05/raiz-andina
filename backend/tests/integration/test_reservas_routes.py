# =============================================================================
# backend/tests/integration/test_reservas_routes.py
# Pruebas de integración — endpoints /api/reservas
# Pollería Leña y Carbón — IS-489 UNSCH 2026
# =============================================================================

import re

import pytest
from datetime import date, timedelta
from app.core.domain.tiempo import hoy_lima


FECHA_FUTURA = str(hoy_lima() + timedelta(days=3))
HORA_PRUEBA = "19:00"


class TestCrearReservaEndpoint:
    """Pruebas para POST /api/reservas."""

    def test_crear_reserva_exitosa(self, client, mesa_familiar, sede_demo):
        """Debe crear reserva y retornar 201 con código."""
        respuesta = client.post(
            "/api/reservas",
            json={
                "sede_id": sede_demo.id,
                "cliente_nombre": "Pedro Rojas",
                "cliente_contacto": "912345678",
                "fecha": FECHA_FUTURA,
                "hora": HORA_PRUEBA,
                "num_personas": 4,
                "tipo_ocasion": "familiar",
            },
        )
        assert respuesta.status_code == 201
        datos = respuesta.get_json()
        assert "codigo_confirmacion" in datos
        assert re.fullmatch(r"RES-[A-HJKMNP-Z2-9]{4}", datos["codigo_confirmacion"])

    def test_crear_reserva_sin_mesa(self, client, sede_demo):
        """Debe retornar 409 si no hay mesa disponible."""
        respuesta = client.post(
            "/api/reservas",
            json={
                "sede_id": sede_demo.id,
                "cliente_nombre": "Ana Torres",
                "cliente_contacto": "987333444",
                "fecha": FECHA_FUTURA,
                "hora": HORA_PRUEBA,
                "num_personas": 4,
                "tipo_ocasion": "familiar",
            },
        )
        assert respuesta.status_code == 409
        assert respuesta.get_json()["detalles"] == [{"lista_espera_disponible": True}]

    def test_segundo_solicitante_recibe_sin_disponibilidad_y_lista_espera(
        self, client, mesa_familiar, sede_demo
    ):
        datos = {
            "sede_id": sede_demo.id,
            "cliente_nombre": "Primer cliente",
            "cliente_contacto": "912345678",
            "fecha": FECHA_FUTURA,
            "hora": HORA_PRUEBA,
            "num_personas": 4,
            "tipo_ocasion": "familiar",
        }
        assert client.post("/api/reservas", json=datos).status_code == 201
        datos["cliente_nombre"] = "Segundo cliente"
        datos["cliente_contacto"] = "987333444"
        respuesta = client.post("/api/reservas", json=datos)

        assert respuesta.status_code == 409
        assert respuesta.get_json()["detalles"] == [{"lista_espera_disponible": True}]

    def test_crear_reserva_fecha_pasada(self, client, sede_demo):
        """Debe retornar 400 con fecha pasada."""
        respuesta = client.post(
            "/api/reservas",
            json={
                "sede_id": sede_demo.id,
                "cliente_nombre": "Luis",
                "cliente_contacto": "987000000",
                "fecha": str(hoy_lima() - timedelta(days=1)),
                "hora": HORA_PRUEBA,
                "num_personas": 4,
                "tipo_ocasion": "familiar",
            },
        )
        assert respuesta.status_code == 400

    def test_crear_reserva_datos_faltantes(self, client):
        """Debe retornar 400 con datos incompletos."""
        respuesta = client.post("/api/reservas", json={"cliente_nombre": "Test"})
        assert respuesta.status_code == 400


class TestDisponibilidadEndpoint:
    """Pruebas para GET /api/reservas/disponibilidad."""

    def test_disponibilidad_con_mesa(self, client, mesa_familiar, sede_demo):
        """Debe retornar disponible True si hay mesa."""
        respuesta = client.get(
            f"/api/reservas/disponibilidad?fecha={FECHA_FUTURA}"
            f"&hora={HORA_PRUEBA}&tipo_ocasion=familiar&num_personas=4&sede_id={sede_demo.id}"
        )
        assert respuesta.status_code == 200
        datos = respuesta.get_json()
        assert "disponible" in datos
        assert datos["disponible"] is True

    def test_disponibilidad_sin_mesa(self, client, sede_demo):
        """Debe retornar disponible False sin mesas."""
        respuesta = client.get(
            f"/api/reservas/disponibilidad?fecha={FECHA_FUTURA}"
            f"&hora={HORA_PRUEBA}&tipo_ocasion=familiar&num_personas=4&sede_id={sede_demo.id}"
        )
        assert respuesta.status_code == 200
        datos = respuesta.get_json()
        assert datos["disponible"] is False


class TestListarReservasEndpoint:
    """Pruebas para GET /api/reservas."""

    def test_listar_sin_token(self, client):
        """Debe retornar 401 sin token."""
        respuesta = client.get("/api/reservas")
        assert respuesta.status_code == 401

    def test_listar_con_token_admin(self, client, token_admin, usuario_admin):
        """Admin debe poder listar reservas."""
        respuesta = client.get("/api/reservas", headers=token_admin)
        assert respuesta.status_code == 200
        assert isinstance(respuesta.get_json(), list)

    def test_listar_con_token_recepcionista(
        self, client, token_recepcionista, usuario_recepcionista
    ):
        """Recepcionista debe poder listar reservas."""
        respuesta = client.get("/api/reservas", headers=token_recepcionista)
        assert respuesta.status_code == 200


class TestActualizarEstadoReservaEndpoint:
    """Pruebas para PATCH /api/reservas/:id/estado."""

    def test_confirmar_reserva(
        self, client, token_admin, usuario_admin, reserva_pendiente
    ):
        """Admin debe poder confirmar una reserva."""
        from app.models.reserva import Reserva

        with client.application.app_context():
            reserva = Reserva.query.filter_by(codigo_confirmacion="POLL-TEST1").first()
            respuesta = client.patch(
                f"/api/reservas/{reserva.id}/estado",
                headers=token_admin,
                json={"estado": "confirmada"},
            )
        assert respuesta.status_code == 200
        assert respuesta.get_json()["estado"] == "confirmada"

    def test_actualizar_estado_sin_token(self, client):
        """Debe retornar 401 sin token."""
        respuesta = client.patch(
            "/api/reservas/1/estado", json={"estado": "confirmada"}
        )
        assert respuesta.status_code == 401


class TestCancelarReservaEndpoint:
    """Pruebas para POST /api/reservas/cancelar."""

    def test_cancelar_reserva_exitosa(self, client, reserva_pendiente):
        """Debe cancelar reserva con código válido."""
        respuesta = client.post(
            "/api/reservas/cancelar", json={"codigo_confirmacion": "POLL-TEST1"}
        )
        assert respuesta.status_code == 200
        assert "message" in respuesta.get_json()

    def test_cancelar_codigo_inexistente(self, client):
        """Debe retornar 404 con código inexistente."""
        respuesta = client.post(
            "/api/reservas/cancelar", json={"codigo_confirmacion": "POLL-NOEXISTE"}
        )
        assert respuesta.status_code == 404


class TestAnticipacionMinimaEndpoint:
    """RN-12 / HU-36 CA4 (Clean 6.70): la reserva exige 60 minutos de anticipación."""

    def _cuerpo(self, sede_id, hora):
        return {
            "sede_id": sede_id, "cliente_nombre": "Pedro Rojas", "cliente_contacto": "912345678",
            "fecha": str(hoy_lima()), "hora": hora, "num_personas": 4, "tipo_ocasion": "familiar",
        }

    def test_rechaza_con_menos_de_una_hora(self, client, mesa_familiar, sede_demo, reloj_13h):
        respuesta = client.post("/api/reservas", json=self._cuerpo(sede_demo.id, "13:30"))
        assert respuesta.status_code == 400
        cuerpo = respuesta.get_json()
        assert cuerpo["campo"] == "hora" and "60 minutos" in cuerpo["error"]

    def test_acepta_con_una_hora_exacta(self, client, mesa_familiar, sede_demo, reloj_13h):
        respuesta = client.post("/api/reservas", json=self._cuerpo(sede_demo.id, "14:00"))
        assert respuesta.status_code == 201

    def test_la_disponibilidad_excluye_horarios_sin_anticipacion(
        self, client, mesa_familiar, sede_demo, reloj_13h
    ):
        respuesta = client.get(
            "/api/reservas/disponibilidad",
            query_string={"sede_id": sede_demo.id, "fecha": str(hoy_lima()), "tipo_ocasion": "familiar", "num_personas": 4},
        )
        sugeridos = respuesta.get_json()["horarios_sugeridos"]
        assert "13:30" not in sugeridos and "14:00" in sugeridos


class TestHorarioDeLaSedeEndpoint:
    """RN-12 / HU-36 CA4 (Clean 6.71): solo se reserva dentro del horario de la sede (11:00-22:00 en pruebas)."""

    def _cuerpo(self, sede_id, hora):
        return {
            "sede_id": sede_id, "cliente_nombre": "Pedro Rojas", "cliente_contacto": "912345678",
            "fecha": FECHA_FUTURA, "hora": hora, "num_personas": 4, "tipo_ocasion": "familiar",
        }

    @pytest.mark.parametrize("hora", ["10:30", "22:30", "03:00"])
    def test_rechaza_fuera_de_horario(self, client, mesa_familiar, sede_demo, hora):
        respuesta = client.post("/api/reservas", json=self._cuerpo(sede_demo.id, hora))
        assert respuesta.status_code == 400
        cuerpo = respuesta.get_json()
        assert cuerpo["campo"] == "hora" and "11:00 a. m. a 10:00 p. m." in cuerpo["error"]

    @pytest.mark.parametrize("hora", ["11:00", "22:00"])
    def test_acepta_los_limites(self, client, mesa_familiar, sede_demo, hora):
        assert client.post("/api/reservas", json=self._cuerpo(sede_demo.id, hora)).status_code == 201

    def test_la_disponibilidad_usa_el_horario_de_la_sede(self, client, mesa_familiar, sede_demo):
        respuesta = client.get(
            "/api/reservas/disponibilidad",
            query_string={"sede_id": sede_demo.id, "fecha": FECHA_FUTURA, "tipo_ocasion": "familiar", "num_personas": 4},
        )
        sugeridos = respuesta.get_json()["horarios_sugeridos"]
        assert sugeridos[0] == "11:00" and sugeridos[-1] == "22:00"
