# =============================================================================
# backend/tests/unit/test_sede_service.py
# Pruebas unitarias — selección de sede (RF-MEN-00)
# Raíz Andina — IS-489 UNSCH 2026
# =============================================================================

from app.services.sede_service import listar_sedes_activas


class TestListarSedesActivas:
    def test_lista_vacia_sin_sedes(self, app):
        with app.app_context():
            assert listar_sedes_activas() == []

    def test_lista_solo_sedes_activas(self, app, session, sede_demo, sede_otra):
        with app.app_context():
            from app.models.sede import Sede

            inactiva = Sede.query.get(sede_otra.id)
            inactiva.activa = False
            session.commit()

            resultado = listar_sedes_activas()
            nombres = [s["nombre"] for s in resultado]
            assert "Sede Central" in nombres
            assert "Sede Otra" not in nombres

    def test_incluye_datos_basicos_de_la_sede(self, app, sede_demo):
        with app.app_context():
            resultado = listar_sedes_activas()
            assert resultado[0]["nombre"] == "Sede Central"
            assert "direccion" in resultado[0]
            assert "hora_apertura" in resultado[0]
