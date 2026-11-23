# =============================================================================
# backend/tests/integration/test_sede_routes.py
# Pruebas de integración — GET /api/sedes (RF-MEN-00)
# Raíz Andina — IS-489 UNSCH 2026
# =============================================================================


class TestSedesEndpoint:
    def test_listar_sedes_publico(self, client, sede_demo):
        """El cliente elige sede antes de ver la carta, sin autenticación."""
        respuesta = client.get("/api/sedes")
        assert respuesta.status_code == 200
        nombres = [s["nombre"] for s in respuesta.get_json()]
        assert "Sede Central" in nombres

    def test_listar_sedes_vacio(self, client):
        respuesta = client.get("/api/sedes")
        assert respuesta.status_code == 200
        assert respuesta.get_json() == []

    def test_no_lista_sedes_inactivas(self, client, app, session, sede_demo, sede_otra):
        with app.app_context():
            from app.models.sede import Sede

            inactiva = Sede.query.get(sede_otra.id)
            inactiva.activa = False
            session.commit()

        respuesta = client.get("/api/sedes")
        nombres = [s["nombre"] for s in respuesta.get_json()]
        assert "Sede Otra" not in nombres
        assert "Sede Central" in nombres
