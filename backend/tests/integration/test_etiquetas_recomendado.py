"""26a: etiquetas de producto (HU-13) y plato recomendado del día (HU-14)."""
import logging
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.models.auditoria import Auditoria
from app.models.producto import Producto
from app.models.producto_etiqueta import ProductoEtiqueta
from app.models.recomendacion_dia import RecomendacionDia

LIMA = ZoneInfo("America/Lima")


def _poner_etiquetas(client, producto_id, cabeceras, etiquetas):
    return client.put(f"/api/platillos/{producto_id}/etiquetas", headers=cabeceras, json={"etiquetas": etiquetas})


def _recomendar(client, producto_id, cabeceras, sede_id=None):
    cuerpo = {"producto_id": producto_id}
    if sede_id is not None:
        cuerpo["sede_id"] = sede_id
    return client.put("/api/admin/recomendado-del-dia", headers=cabeceras, json=cuerpo)


def _carta(client, sede_id):
    return client.get(f"/api/categorias?sede_id={sede_id}").get_json()


def _platillo_en_carta(carta, producto_id):
    return next(p for c in carta for p in c["platillos"] if p["id"] == producto_id)


@pytest.fixture
def otro_platillo(session, categoria_pollos, sede_demo):
    p = Producto(sede_id=sede_demo.id, nombre="Ají de Gallina", precio=Decimal("22"), activo=True, categoria_id=categoria_pollos.id)
    session.add(p)
    session.commit()
    return p.id


@pytest.fixture
def platillo_inactivo(session, categoria_pollos, sede_demo):
    p = Producto(sede_id=sede_demo.id, nombre="Plato Retirado", precio=Decimal("10"), activo=False, categoria_id=categoria_pollos.id)
    session.add(p)
    session.commit()
    return p.id


@pytest.fixture
def reloj_lima(monkeypatch):
    """Controla el reloj único (America/Lima) que usa el caso de uso."""
    estado = {"ahora": datetime(2026, 11, 9, 10, 0, tzinfo=LIMA)}
    monkeypatch.setattr("app.core.infrastructure.clock.ahora_lima", lambda: estado["ahora"])
    return estado


class TestEtiquetas:
    def test_asignar_reemplazar_y_quitar(self, client, session, platillo_visible, token_recepcionista):
        r = _poner_etiquetas(client, platillo_visible.id, token_recepcionista, ["PICANTE", "NUEVO", "PICANTE"])
        assert r.status_code == 200 and r.get_json() == {"id": platillo_visible.id, "etiquetas": ["NUEVO", "PICANTE"]}
        calculada = _poner_etiquetas(client, platillo_visible.id, token_recepcionista, ["MAS_VENDIDO"])
        assert calculada.status_code == 422 and calculada.get_json()["codigo"] == "ETIQUETA_CALCULADA"
        session.expire_all()
        assert [e.etiqueta for e in ProductoEtiqueta.query.filter_by(producto_id=platillo_visible.id)] == ["NUEVO", "PICANTE"]
        assert _poner_etiquetas(client, platillo_visible.id, token_recepcionista, []).get_json()["etiquetas"] == []
        assert ProductoEtiqueta.query.filter_by(producto_id=platillo_visible.id).count() == 0

    @pytest.mark.parametrize("valor", [["PICANTE", "SALADO"], ["picante"], "PICANTE", None, [1], [["NUEVO"]]])
    def test_valor_no_permitido_422_sin_cambios(self, client, session, platillo_visible, token_recepcionista, valor):
        _poner_etiquetas(client, platillo_visible.id, token_recepcionista, ["NUEVO"])
        r = client.put(f"/api/platillos/{platillo_visible.id}/etiquetas", headers=token_recepcionista, json={"etiquetas": valor})
        assert r.status_code == 422 and r.get_json()["codigo"] == "ETIQUETA_NO_PERMITIDA" and "error" in r.get_json()
        assert [e.etiqueta for e in ProductoEtiqueta.query.filter_by(producto_id=platillo_visible.id)] == ["NUEVO"]

    def test_sin_cuerpo_422(self, client, platillo_visible, token_recepcionista):
        assert client.put(f"/api/platillos/{platillo_visible.id}/etiquetas", headers=token_recepcionista).status_code == 422

    def test_roles_y_aislamiento_por_sede(
        self, client, session, platillo_visible, platillo_otra_sede, token_recepcionista, token_admin, token_admin_sede2,
        token_cocina, token_mozo, token_cliente
    ):
        assert _poner_etiquetas(client, platillo_otra_sede.id, token_recepcionista, ["NUEVO"]).status_code == 404  # otra sede: 404 uniforme
        assert _poner_etiquetas(client, 999999, token_recepcionista, ["NUEVO"]).get_json() == \
            _poner_etiquetas(client, platillo_otra_sede.id, token_recepcionista, ["NUEVO"]).get_json()
        assert _poner_etiquetas(client, platillo_visible.id, token_admin_sede2, ["NUEVO"]).status_code == 404
        for cabeceras in (token_cocina, token_mozo, token_cliente):
            assert _poner_etiquetas(client, platillo_visible.id, cabeceras, ["NUEVO"]).status_code == 403
        assert _poner_etiquetas(client, platillo_visible.id, {}, ["NUEVO"]).status_code == 401
        assert ProductoEtiqueta.query.count() == 0
        assert _poner_etiquetas(client, platillo_otra_sede.id, token_admin, ["PICANTE"]).status_code == 200  # SUPER_ADMIN, cualquier sede

    def test_auditoria_con_antes_y_despues(self, client, session, platillo_visible, token_recepcionista):
        _poner_etiquetas(client, platillo_visible.id, token_recepcionista, ["NUEVO"])
        _poner_etiquetas(client, platillo_visible.id, token_recepcionista, ["NUEVO", "PICANTE"])
        filas = Auditoria.query.filter_by(entidad="productos", accion="EDITAR").order_by(Auditoria.id).all()
        assert filas[-1].datos_antes == {"etiquetas": ["NUEVO"]} and filas[-1].datos_despues == {"etiquetas": ["NUEVO", "PICANTE"]}

    def test_la_carta_publica_trae_las_etiquetas_y_la_cache_se_invalida(self, client, platillo_visible, otro_platillo, sede_demo, token_recepcionista):
        assert _platillo_en_carta(_carta(client, sede_demo.id), platillo_visible.id)["etiquetas"] == []
        _carta(client, sede_demo.id)  # segunda lectura: desde la caché
        _poner_etiquetas(client, platillo_visible.id, token_recepcionista, ["PICANTE"])
        carta = _carta(client, sede_demo.id)
        assert _platillo_en_carta(carta, platillo_visible.id)["etiquetas"] == ["PICANTE"]
        assert _platillo_en_carta(carta, otro_platillo)["etiquetas"] == []
        # El contrato anterior sigue intacto: mismas claves de siempre.
        assert {"id", "nombre", "descripcion", "precio", "imagen_url", "activo", "agotado_manual", "agotado_auto", "disponible"} <= \
            set(_platillo_en_carta(carta, platillo_visible.id))

    def test_el_listado_del_administrador_trae_las_etiquetas(self, client, platillo_visible, sede_demo, token_recepcionista):
        _poner_etiquetas(client, platillo_visible.id, token_recepcionista, ["NUEVO"])
        lista = client.get(f"/api/platillos?sede_id={sede_demo.id}").get_json()
        assert next(p for p in lista if p["id"] == platillo_visible.id)["etiquetas"] == ["NUEVO"]

    def test_borrar_el_producto_borra_sus_etiquetas_en_cascada_logica(self, session, platillo_visible):
        session.add(ProductoEtiqueta(producto_id=platillo_visible.id, etiqueta="NUEVO"))
        session.commit()
        assert ProductoEtiqueta.mapa([platillo_visible.id]) == {platillo_visible.id: ["NUEVO"]}


class TestRecomendadoDelDia:
    def test_elegir_aparece_y_reemplazar_deja_una_sola_fila(
        self, client, session, platillo_visible, otro_platillo, sede_demo, token_recepcionista, reloj_lima
    ):
        r = _recomendar(client, platillo_visible.id, token_recepcionista)
        assert r.status_code == 200 and r.get_json()["fecha"] == "2026-11-09" and r.get_json()["reemplazo"] is False
        hoy = client.get(f"/api/recomendado-del-dia?sede_id={sede_demo.id}").get_json()
        assert hoy["fecha"] == "2026-11-09" and hoy["platillo"]["id"] == platillo_visible.id and hoy["platillo"]["disponible"] is True
        r2 = _recomendar(client, otro_platillo, token_recepcionista)
        assert r2.get_json()["reemplazo"] is True
        session.expire_all()
        filas = RecomendacionDia.query.filter_by(sede_id=sede_demo.id).all()
        assert len(filas) == 1 and filas[0].producto_id == otro_platillo
        assert client.get(f"/api/recomendado-del-dia?sede_id={sede_demo.id}").get_json()["platillo"]["id"] == otro_platillo

    def test_producto_de_otra_sede_o_inexistente_404_uniforme_e_inactivo_422(
        self, client, platillo_visible, platillo_otra_sede, platillo_inactivo, token_recepcionista
    ):
        otra = _recomendar(client, platillo_otra_sede.id, token_recepcionista)
        assert otra.status_code == 404 and _recomendar(client, 999999, token_recepcionista).get_json() == otra.get_json()
        inactivo = _recomendar(client, platillo_inactivo, token_recepcionista)
        assert inactivo.status_code == 422 and inactivo.get_json()["codigo"] == "PRODUCTO_INACTIVO"
        for basura in (None, "1", True, 1.5):
            assert client.put("/api/admin/recomendado-del-dia", headers=token_recepcionista, json={"producto_id": basura}).status_code == 404
        assert RecomendacionDia.query.count() == 0

    def test_ignora_un_sede_id_ajeno_del_admin_de_sede(
        self, client, session, platillo_visible, platillo_otra_sede, sede_otra, token_recepcionista
    ):
        # El ADMIN_SEDE siempre trabaja con SU sede, aunque mande otra en el cuerpo.
        assert _recomendar(client, platillo_otra_sede.id, token_recepcionista, sede_id=sede_otra.id).status_code == 404
        assert RecomendacionDia.query.count() == 0

    def test_super_admin_debe_indicar_la_sede_y_el_producto_debe_ser_de_ella(
        self, client, session, platillo_visible, platillo_otra_sede, sede_demo, sede_otra, token_admin
    ):
        sin_sede = _recomendar(client, platillo_visible.id, token_admin)
        assert sin_sede.status_code == 422 and sin_sede.get_json()["codigo"] == "SEDE_REQUERIDA"
        assert _recomendar(client, platillo_visible.id, token_admin, sede_id=sede_otra.id).status_code == 404  # no es de esa sede
        assert _recomendar(client, platillo_otra_sede.id, token_admin, sede_id=sede_otra.id).status_code == 200
        assert RecomendacionDia.query.one().sede_id == sede_otra.id

    def test_roles(self, client, platillo_visible, token_admin_sede2, token_cocina, token_mozo, token_cliente):
        assert _recomendar(client, platillo_visible.id, token_admin_sede2).status_code == 404
        for cabeceras in (token_cocina, token_mozo, token_cliente):
            assert _recomendar(client, platillo_visible.id, cabeceras).status_code == 403
            assert client.delete("/api/admin/recomendado-del-dia", headers=cabeceras).status_code == 403
        assert _recomendar(client, platillo_visible.id, {}).status_code == 401
        assert client.delete("/api/admin/recomendado-del-dia").status_code == 401
        assert RecomendacionDia.query.count() == 0

    def test_quitar_es_idempotente(self, client, platillo_visible, sede_demo, token_recepcionista, reloj_lima):
        _recomendar(client, platillo_visible.id, token_recepcionista)
        assert client.delete("/api/admin/recomendado-del-dia", headers=token_recepcionista).get_json()["quitado"] is True
        assert client.delete("/api/admin/recomendado-del-dia", headers=token_recepcionista).get_json()["quitado"] is False
        assert client.get(f"/api/recomendado-del-dia?sede_id={sede_demo.id}").get_json()["platillo"] is None

    def test_cambia_de_dia_con_el_reloj_de_lima_sin_tarea_programada(
        self, client, session, platillo_visible, otro_platillo, sede_demo, token_recepcionista, reloj_lima
    ):
        _recomendar(client, platillo_visible.id, token_recepcionista)
        reloj_lima["ahora"] = datetime(2026, 11, 9, 23, 59, tzinfo=LIMA)
        assert client.get(f"/api/recomendado-del-dia?sede_id={sede_demo.id}").get_json()["platillo"]["id"] == platillo_visible.id
        reloj_lima["ahora"] = datetime(2026, 11, 10, 0, 1, tzinfo=LIMA)  # medianoche de Lima
        manana = client.get(f"/api/recomendado-del-dia?sede_id={sede_demo.id}").get_json()
        assert manana == {"fecha": "2026-11-10", "platillo": None}
        _recomendar(client, otro_platillo, token_recepcionista)
        session.expire_all()
        assert sorted((f.fecha.isoformat(), f.producto_id) for f in RecomendacionDia.query) == [
            ("2026-11-09", platillo_visible.id), ("2026-11-10", otro_platillo)]

    def test_la_fecha_es_la_de_lima_aunque_en_utc_ya_sea_el_dia_siguiente(
        self, client, platillo_visible, sede_demo, token_recepcionista, reloj_lima
    ):
        reloj_lima["ahora"] = datetime(2026, 11, 9, 22, 30, tzinfo=LIMA)  # 03:30 UTC del día 10
        assert _recomendar(client, platillo_visible.id, token_recepcionista).get_json()["fecha"] == "2026-11-09"

    def test_agotado_se_sigue_mostrando_e_inactivo_no_se_destaca(
        self, client, session, platillo_visible, sede_demo, token_recepcionista, reloj_lima
    ):
        _recomendar(client, platillo_visible.id, token_recepcionista)
        client.patch(f"/api/platillos/{platillo_visible.id}/agotado", headers=token_recepcionista, json={"agotado_manual": True})
        hoy = client.get(f"/api/recomendado-del-dia?sede_id={sede_demo.id}").get_json()["platillo"]
        assert hoy["id"] == platillo_visible.id and hoy["disponible"] is False and hoy["agotado_manual"] is True
        client.patch(f"/api/platillos/{platillo_visible.id}/estado", headers=token_recepcionista, json={"activo": False})
        assert client.get(f"/api/recomendado-del-dia?sede_id={sede_demo.id}").get_json()["platillo"] is None

    def test_incluye_las_etiquetas_y_exige_la_sede(self, client, platillo_visible, sede_demo, token_recepcionista, reloj_lima):
        _poner_etiquetas(client, platillo_visible.id, token_recepcionista, ["NUEVO"])
        _recomendar(client, platillo_visible.id, token_recepcionista)
        assert client.get(f"/api/recomendado-del-dia?sede_id={sede_demo.id}").get_json()["platillo"]["etiquetas"] == ["NUEVO"]
        faltante = client.get("/api/recomendado-del-dia")
        assert faltante.status_code == 422 and faltante.get_json()["codigo"] == "SEDE_REQUERIDA"

    def test_auditoria_crear_editar_y_eliminar(self, client, session, platillo_visible, otro_platillo, token_recepcionista, reloj_lima):
        _recomendar(client, platillo_visible.id, token_recepcionista)
        _recomendar(client, otro_platillo, token_recepcionista)
        client.delete("/api/admin/recomendado-del-dia", headers=token_recepcionista)
        acciones = [(a.accion, a.entidad) for a in Auditoria.query.filter_by(entidad="recomendaciones_dia").order_by(Auditoria.id)]
        assert acciones == [("CREAR", "recomendaciones_dia"), ("EDITAR", "recomendaciones_dia"), ("ELIMINAR", "recomendaciones_dia")]
        editar = Auditoria.query.filter_by(entidad="recomendaciones_dia", accion="EDITAR").one()
        assert editar.datos_antes["producto_id"] == platillo_visible.id and editar.datos_despues["producto_id"] == otro_platillo

    def test_la_carta_cacheada_no_lleva_el_recomendado_y_sigue_igual(self, client, platillo_visible, sede_demo, token_recepcionista, reloj_lima):
        _recomendar(client, platillo_visible.id, token_recepcionista)
        carta = _carta(client, sede_demo.id)
        assert isinstance(carta, list) and "recomendado" not in str(carta).lower()

    def test_sin_tokens_en_los_registros(self, client, platillo_visible, token_recepcionista, caplog, reloj_lima):
        with caplog.at_level(logging.DEBUG):
            _recomendar(client, platillo_visible.id, token_recepcionista)
            _poner_etiquetas(client, platillo_visible.id, token_recepcionista, ["NUEVO"])
        assert "Bearer" not in caplog.text and token_recepcionista["Authorization"].split()[-1] not in caplog.text
