# =============================================================================
# backend/tests/integration/test_parametros_routes.py
# Paso 15 — Parámetros del sistema (RF-ADM-06, HU-52)
# Raíz Andina — IS-489 UNSCH 2026
# =============================================================================
import pytest

from app.extensions import db
from app.models.parametro import Parametro


@pytest.fixture
def parametros(app, session, sede_demo):
    session.add_all(
        [
            Parametro(sede_id=None, clave="costo_delivery_fijo", valor="5.00", descripcion="Costo"),
            Parametro(sede_id=None, clave="tiempo_prep_promedio_min", valor="15", descripcion="Prep"),
            Parametro(
                sede_id=sede_demo.id, clave="tiempo_prep_promedio_min", valor="25", descripcion="Prep sede"
            ),
        ]
    )
    session.commit()
    return {(p.clave, p.sede_id): p.id for p in Parametro.query.all()}


class TestListarParametros:
    def test_super_admin_ve_globales_y_de_sede(self, client, token_admin, parametros, sede_demo):
        respuesta = client.get("/api/admin/parametros", headers=token_admin)
        assert respuesta.status_code == 200
        datos = respuesta.get_json()
        assert len(datos) == 3
        assert {"id", "clave", "valor", "descripcion", "sede_id"} <= set(datos[0])
        assert {d["sede_id"] for d in datos} == {None, sede_demo.id}

    def test_admin_sede_no_puede(self, client, token_recepcionista, parametros):
        assert client.get("/api/admin/parametros", headers=token_recepcionista).status_code == 403

    def test_cocina_y_cliente_no_pueden(self, client, token_cocina, token_cliente, parametros):
        assert client.get("/api/admin/parametros", headers=token_cocina).status_code == 403
        assert client.get("/api/admin/parametros", headers=token_cliente).status_code == 403

    def test_sin_token_da_401(self, client):
        assert client.get("/api/admin/parametros").status_code == 401


class TestActualizarParametro:
    def test_super_admin_cambia_el_valor(self, client, token_admin, parametros):
        pid = parametros[("costo_delivery_fijo", None)]
        respuesta = client.put(f"/api/admin/parametros/{pid}", json={"valor": "7.50"}, headers=token_admin)
        assert respuesta.status_code == 200
        assert respuesta.get_json()["valor"] == "7.50"
        assert db.session.get(Parametro, pid).valor == "7.50"

    def test_acepta_numeros_y_los_guarda_como_texto(self, client, token_admin, parametros):
        pid = parametros[("tiempo_prep_promedio_min", None)]
        respuesta = client.put(f"/api/admin/parametros/{pid}", json={"valor": 20}, headers=token_admin)
        assert respuesta.status_code == 200
        assert respuesta.get_json()["valor"] == "20"

    def test_el_cambio_aplica_de_inmediato_sin_cache(self, client, token_admin, parametros):
        """HU-52 CA2: los servicios leen de la BD en cada operación."""
        assert Parametro.get_valor("costo_delivery_fijo") == "5.00"
        pid = parametros[("costo_delivery_fijo", None)]
        client.put(f"/api/admin/parametros/{pid}", json={"valor": "9.00"}, headers=token_admin)
        assert Parametro.get_valor("costo_delivery_fijo") == "9.00"

    def test_admin_sede_no_puede(self, client, token_recepcionista, parametros):
        pid = parametros[("costo_delivery_fijo", None)]
        respuesta = client.put(
            f"/api/admin/parametros/{pid}", json={"valor": "1"}, headers=token_recepcionista
        )
        assert respuesta.status_code == 403
        assert db.session.get(Parametro, pid).valor == "5.00"

    def test_parametro_inexistente_da_404(self, client, token_admin):
        respuesta = client.put("/api/admin/parametros/9999", json={"valor": "1"}, headers=token_admin)
        assert respuesta.status_code == 404

    @pytest.mark.parametrize(
        "body",
        [{}, {"valor": ""}, {"valor": "   "}, {"valor": "x" * 101}, {"valor": None}, {"valor": True}],
    )
    def test_valor_invalido_da_400(self, client, token_admin, parametros, body):
        pid = parametros[("costo_delivery_fijo", None)]
        assert client.put(f"/api/admin/parametros/{pid}", json=body, headers=token_admin).status_code == 400
        assert db.session.get(Parametro, pid).valor == "5.00"


# ---------------------------------------------------------------- rediseño: metadatos, rangos y auditoría
class TestMetadatosDelListado:
    def test_cada_parametro_trae_grupo_nombre_descripcion_unidad_limites_y_defecto(self, client, token_admin, parametros):
        datos = client.get("/api/admin/parametros", headers=token_admin).get_json()
        costo = next(d for d in datos if d["clave"] == "costo_delivery_fijo")
        assert costo["grupo"] == "Pedidos" and costo["nombre"] == "Costo fijo de delivery"
        assert costo["unidad"] == "S/" and costo["tipo"] == "soles"
        assert (costo["minimo"], costo["maximo"], costo["valor_defecto"]) == ("0", "50", "5.00")
        assert "delivery" in costo["descripcion"].lower() and costo["referencia"] == "Costo"
        assert costo["solo_lectura"] is False and costo["modificado_en"] is None and costo["modificado_por"] is None
        for d in datos:
            assert d["grupo"] in ("Pedidos", "Pagos", "Reservas", "Lista de espera", "Fidelización", "Otros")
            assert d["descripcion"] and d["unidad"] and d["minimo"] and d["maximo"] and d["valor_defecto"]

    def test_una_clave_desconocida_va_a_otros_como_texto(self, client, token_admin, session):
        session.add(Parametro(sede_id=None, clave="nombre_negocio", valor="Raíz Andina", descripcion="Nombre"))
        session.commit()
        fila = next(d for d in client.get("/api/admin/parametros", headers=token_admin).get_json() if d["clave"] == "nombre_negocio")
        assert fila["grupo"] == "Otros" and fila["tipo"] == "texto" and fila["minimo"] is None and fila["solo_lectura"] is False

    def test_los_parametros_de_fidelizacion_son_de_solo_lectura(self, client, token_admin, session):
        session.add(Parametro(sede_id=None, clave="nivel_oro_min", valor="1500", descripcion="RN-09"))
        session.commit()
        fila = next(d for d in client.get("/api/admin/parametros", headers=token_admin).get_json() if d["clave"] == "nivel_oro_min")
        assert fila["grupo"] == "Fidelización" and fila["solo_lectura"] is True and fila["unidad"] == "puntos"


class TestValidacionDeRango:
    @pytest.mark.parametrize("clave, valor, en_mensaje", [
        ("tiempo_prep_promedio_min", "0", "entre 1 y 120 minutos"),
        ("tiempo_prep_promedio_min", "121", "entre 1 y 120 minutos"),
        ("tiempo_prep_promedio_min", "abc", "número entero"),
        ("tiempo_prep_promedio_min", "15.5", "número entero"),
        ("costo_delivery_fijo", "51", "entre S/ 0.00 y S/ 50.00"),
        ("costo_delivery_fijo", "-1", "entre S/ 0.00 y S/ 50.00"),
        ("costo_delivery_fijo", "5.123", "2 decimales"),
    ])
    def test_un_valor_fuera_de_rango_da_422_con_el_rango_en_el_mensaje(self, client, token_admin, parametros, clave, valor, en_mensaje):
        pid = parametros[(clave, None)]
        antes = db.session.get(Parametro, pid).valor
        respuesta = client.put(f"/api/admin/parametros/{pid}", json={"valor": valor}, headers=token_admin)
        assert respuesta.status_code == 422
        assert en_mensaje in respuesta.get_json()["error"] and respuesta.get_json()["campo"] == "valor"
        assert db.session.get(Parametro, pid).valor == antes

    def test_un_valor_valido_se_normaliza_y_acepta_coma_decimal(self, client, token_admin, parametros):
        pid = parametros[("costo_delivery_fijo", None)]
        assert client.put(f"/api/admin/parametros/{pid}", json={"valor": "7,5"}, headers=token_admin).get_json()["valor"] == "7.50"
        assert client.put(f"/api/admin/parametros/{pid}", json={"valor": 0}, headers=token_admin).get_json()["valor"] == "0.00"
        pid = parametros[("tiempo_prep_promedio_min", None)]
        assert client.put(f"/api/admin/parametros/{pid}", json={"valor": " 20 "}, headers=token_admin).get_json()["valor"] == "20"

    def test_el_cambio_queda_en_auditoria_con_valor_anterior_y_nuevo_y_se_ve_en_el_listado(self, app, client, token_admin, parametros):
        from app.models.auditoria import Auditoria

        pid = parametros[("costo_delivery_fijo", None)]
        assert client.put(f"/api/admin/parametros/{pid}", json={"valor": "6.50"}, headers=token_admin).status_code == 200
        fila = Auditoria.query.filter_by(entidad="parametros", entidad_id=pid, accion="EDITAR").one()
        assert fila.datos_antes["valor"] == "5.00" and fila.datos_despues["valor"] == "6.50"
        assert fila.datos_despues["clave"] == "costo_delivery_fijo"
        listado = next(d for d in client.get("/api/admin/parametros", headers=token_admin).get_json() if d["id"] == pid)
        assert listado["modificado_por"] == "Admin Prueba" and listado["modificado_en"]

    def test_fidelizacion_no_se_edita_desde_este_endpoint(self, client, token_admin, session):
        session.add(Parametro(sede_id=None, clave="puntos_por_sol", valor="1", descripcion="RN-08"))
        session.commit()
        pid = Parametro.query.filter_by(clave="puntos_por_sol").one().id
        respuesta = client.put(f"/api/admin/parametros/{pid}", json={"valor": "2"}, headers=token_admin)
        assert respuesta.status_code == 409 and "pestaña Fidelización" in respuesta.get_json()["error"]
        assert db.session.get(Parametro, pid).valor == "1"

    def test_los_demas_roles_reciben_403_al_listar_y_al_editar(self, client, token_recepcionista, token_cocina, token_mozo, token_cliente, parametros):
        pid = parametros[("costo_delivery_fijo", None)]
        for token in (token_recepcionista, token_cocina, token_mozo, token_cliente):
            assert client.get("/api/admin/parametros", headers=token).status_code == 403
            assert client.put(f"/api/admin/parametros/{pid}", json={"valor": "6"}, headers=token).status_code == 403
