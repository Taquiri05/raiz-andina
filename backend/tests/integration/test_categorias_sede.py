"""Categorías configurables por sede (Menú): permisos, aislamiento, reglas de eliminar, orden, caché y auditoría."""
import pytest

from app.models.auditoria import Auditoria
from app.models.categoria import Categoria
from app.models.producto import Producto
from app.modules.menu.domain.categorias import CATEGORIAS_INICIALES, normalizar_nombre, orden_valido

BASE = "/api/admin/categorias"


def _crear(client, cabecera, nombre, **extra):
    return client.post(BASE, headers=cabecera, json={"nombre": nombre, **extra})


def _nombres_carta(client, sede_id):
    return [c["nombre"] for c in client.get(f"/api/categorias?sede_id={sede_id}").get_json()]


def _producto(session, sede_id, categoria_id, nombre="Plato de prueba", activo=True):
    producto = Producto(sede_id=sede_id, categoria_id=categoria_id, nombre=nombre, precio=10, activo=activo)
    session.add(producto)
    session.commit()
    return producto.id


NO_ENCONTRADA = {"error": "Categoría no encontrada.", "codigo": "CATEGORIA_NO_ENCONTRADA"}


# ------------------------------------------------------------------------------------------- dominio
class TestDominio:
    def test_normalizar_nombre_compacta_espacios(self):
        assert normalizar_nombre("  Platos   Marinos ") == "Platos Marinos" and normalizar_nombre(None) == ""

    def test_orden_valido_exige_todas_una_vez(self):
        assert orden_valido([3, 1, 2], [1, 2, 3])
        assert not orden_valido([1, 2], [1, 2, 3]) and not orden_valido([1, 1, 2, 3], [1, 2, 3]) and not orden_valido([1, 2, 3, 4], [1, 2, 3])

    def test_las_siete_iniciales(self):
        assert CATEGORIAS_INICIALES == ("Platos Criollos", "Chifas", "Alitas", "Tallarines", "Caldos", "Bebidas", "Postres")

    def test_la_migracion_encadena_con_la_anterior(self):
        import importlib.util
        from pathlib import Path

        ruta = Path(__file__).parents[2] / "migrations" / "versions" / "d4a7b9e1c3f2_categorias_por_sede.py"
        spec = importlib.util.spec_from_file_location("mig_categorias", ruta)
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        assert modulo.revision == "d4a7b9e1c3f2" and modulo.down_revision == "c7e2a9d4b6f1"
        assert callable(modulo.upgrade) and callable(modulo.downgrade)


# ------------------------------------------------------------------------------------------- permisos
class TestPermisos:
    @pytest.mark.parametrize("rol", ["cliente", "cocina", "mozo"])
    def test_otros_roles_reciben_403(self, client, sede_demo, token_cliente, token_cocina, token_mozo, rol):
        cabecera = {"cliente": token_cliente, "cocina": token_cocina, "mozo": token_mozo}[rol]
        assert client.get(f"{BASE}?sede_id={sede_demo.id}", headers=cabecera).status_code == 403
        assert _crear(client, cabecera, "Pollo").status_code == 403
        assert client.patch(f"{BASE}/orden", headers=cabecera, json={"ids": [1]}).status_code == 403

    def test_sin_sesion_recibe_401(self, client):
        assert client.get(BASE).status_code == 401
        assert client.post(BASE, json={"nombre": "Pollo"}).status_code == 401

    def test_super_admin_debe_indicar_la_sede(self, client, token_admin):
        r = client.get(BASE, headers=token_admin)
        assert r.status_code == 422 and r.get_json()["codigo"] == "SEDE_REQUERIDA"
        assert _crear(client, token_admin, "Pollo").status_code == 422

    def test_admin_sede_solo_ve_las_suyas(self, client, session, sede_demo, sede_otra, token_recepcionista, token_admin):
        _crear(client, token_admin, "Solo Otra", sede_id=sede_otra.id)
        _crear(client, token_recepcionista, "Solo Mia")
        propias = client.get(BASE, headers=token_recepcionista).get_json()
        assert [c["nombre"] for c in propias] == ["Solo Mia"] and propias[0]["sede_id"] == sede_demo.id
        # Aunque pida otra sede por la URL, el alcance sale del JWT.
        assert [c["nombre"] for c in client.get(f"{BASE}?sede_id={sede_otra.id}", headers=token_recepcionista).get_json()] == ["Solo Mia"]

    def test_admin_sede_crea_en_su_sede_ignorando_el_sede_id_del_cuerpo(self, client, session, sede_demo, sede_otra, token_recepcionista):
        r = _crear(client, token_recepcionista, "Pollo", sede_id=sede_otra.id)
        assert r.status_code == 201 and r.get_json()["sede_id"] == sede_demo.id

    def test_hueco_de_aislamiento_cerrado_admin_de_otra_sede_recibe_404_uniforme(
        self, client, session, sede_demo, token_recepcionista, token_admin_sede2
    ):
        cid = _crear(client, token_recepcionista, "Privada").get_json()["id"]
        otra = _crear(client, token_recepcionista, "Para mover").get_json()["id"]
        ajeno = [
            client.put(f"{BASE}/{cid}", headers=token_admin_sede2, json={"nombre": "Hackeada"}),
            client.put(f"/api/categorias/{cid}", headers=token_admin_sede2, json={"activo": False}),
            client.delete(f"{BASE}/{cid}", headers=token_admin_sede2),
            client.delete(f"/api/categorias/{cid}?mover_a={otra}", headers=token_admin_sede2),
        ]
        inexistente = client.put(f"{BASE}/99999", headers=token_admin_sede2, json={"nombre": "Xx"})
        for r in ajeno + [inexistente]:
            assert r.status_code == 404 and r.get_json() == NO_ENCONTRADA
        session.expire_all()
        assert session.get(Categoria, cid).nombre == "Privada" and session.get(Categoria, cid).activo

    def test_mover_a_una_categoria_de_otra_sede_da_404(self, client, session, sede_demo, sede_otra, token_recepcionista, token_admin):
        origen = _crear(client, token_recepcionista, "Origen").get_json()["id"]
        ajena = _crear(client, token_admin, "Ajena", sede_id=sede_otra.id).get_json()["id"]
        _producto(session, sede_demo.id, origen)
        r = client.delete(f"{BASE}/{origen}?mover_a={ajena}", headers=token_recepcionista)
        assert r.status_code == 404 and r.get_json() == NO_ENCONTRADA
        session.expire_all()
        assert session.get(Categoria, origen) is not None

    def test_super_admin_opera_en_cualquier_sede(self, client, sede_otra, token_admin):
        cid = _crear(client, token_admin, "Pollo", sede_id=sede_otra.id).get_json()["id"]
        assert client.put(f"{BASE}/{cid}", headers=token_admin, json={"nombre": "Pollos"}).status_code == 200
        assert client.delete(f"{BASE}/{cid}", headers=token_admin).status_code == 200


# ------------------------------------------------------------------------------------------- crear y renombrar
class TestCrearYRenombrar:
    def test_crear_asigna_el_siguiente_orden(self, client, token_recepcionista):
        a = _crear(client, token_recepcionista, "Pollo").get_json()
        b = _crear(client, token_recepcionista, "Carnes").get_json()
        assert (a["orden"], b["orden"]) == (1, 2) and b["activo"] is True

    def test_nombre_unico_por_sede_sin_distinguir_mayusculas_pero_repetible_en_otra_sede(
        self, client, sede_otra, token_recepcionista, token_admin
    ):
        assert _crear(client, token_recepcionista, "Cocteles").status_code == 201
        r = _crear(client, token_recepcionista, "  cocteles ")
        assert r.status_code == 409 and r.get_json()["codigo"] == "CATEGORIA_DUPLICADA" and r.get_json()["campo"] == "nombre"
        assert _crear(client, token_admin, "Cocteles", sede_id=sede_otra.id).status_code == 201

    @pytest.mark.parametrize("nombre", ["A", " ", "x" * 101])
    def test_nombre_invalido(self, client, token_recepcionista, nombre):
        assert _crear(client, token_recepcionista, nombre).status_code in (400, 422)

    def test_renombrar_y_describir_y_duplicado(self, client, token_recepcionista):
        a = _crear(client, token_recepcionista, "Pollo").get_json()["id"]
        _crear(client, token_recepcionista, "Carnes")
        r = client.put(f"{BASE}/{a}", headers=token_recepcionista, json={"nombre": "Pollos a la brasa", "descripcion": "Leña"})
        assert r.status_code == 200 and r.get_json()["nombre"] == "Pollos a la brasa" and r.get_json()["descripcion"] == "Leña"
        dup = client.put(f"{BASE}/{a}", headers=token_recepcionista, json={"nombre": "carnes"})
        assert dup.status_code == 409 and dup.get_json()["codigo"] == "CATEGORIA_DUPLICADA"


# ------------------------------------------------------------------------------------------- ocultar, orden, caché
class TestCartaOcultarYOrden:
    def test_ocultar_la_saca_de_la_carta_y_mostrarla_la_devuelve_con_la_cache_invalidada(
        self, client, session, sede_demo, token_recepcionista
    ):
        cid = _crear(client, token_recepcionista, "Cocteles").get_json()["id"]
        _producto(session, sede_demo.id, cid)
        assert "Cocteles" in _nombres_carta(client, sede_demo.id)  # llena la caché de la sede
        client.put(f"{BASE}/{cid}", headers=token_recepcionista, json={"activo": False})
        assert "Cocteles" not in _nombres_carta(client, sede_demo.id)
        # Sigue en el panel (con su conteo) aunque esté oculta.
        panel = {c["nombre"]: c for c in client.get(BASE, headers=token_recepcionista).get_json()}
        assert panel["Cocteles"]["activo"] is False and panel["Cocteles"]["total_productos"] == 1
        client.put(f"{BASE}/{cid}", headers=token_recepcionista, json={"activo": True})
        assert "Cocteles" in _nombres_carta(client, sede_demo.id)

    def test_la_carta_de_una_sede_no_muestra_las_categorias_de_otra(self, client, sede_demo, sede_otra, token_recepcionista, token_admin):
        _crear(client, token_recepcionista, "De demo")
        _crear(client, token_admin, "De otra", sede_id=sede_otra.id)
        assert _nombres_carta(client, sede_demo.id) == ["De demo"] and _nombres_carta(client, sede_otra.id) == ["De otra"]

    def test_ordenar_cambia_el_orden_de_la_carta_y_audita_solo_lo_que_cambio(self, client, sede_demo, token_recepcionista):
        ids = [_crear(client, token_recepcionista, n).get_json()["id"] for n in ("Pollo", "Carnes", "Cocteles")]
        assert _nombres_carta(client, sede_demo.id) == ["Pollo", "Carnes", "Cocteles"]
        Auditoria.query.delete()
        r = client.patch(f"{BASE}/orden", headers=token_recepcionista, json={"ids": [ids[2], ids[0], ids[1]]})
        assert r.status_code == 200 and [c["nombre"] for c in r.get_json()] == ["Cocteles", "Pollo", "Carnes"]
        assert _nombres_carta(client, sede_demo.id) == ["Cocteles", "Pollo", "Carnes"]
        assert Auditoria.query.filter_by(entidad="categorias", accion="EDITAR").count() == 3
        Auditoria.query.delete()
        client.patch(f"{BASE}/orden", headers=token_recepcionista, json={"ids": [ids[2], ids[0], ids[1]]})  # sin cambios
        assert Auditoria.query.count() == 0

    def test_orden_incompleto_repetido_o_con_ajenas_da_422(self, client, sede_otra, token_recepcionista, token_admin):
        a = _crear(client, token_recepcionista, "Pollo").get_json()["id"]
        b = _crear(client, token_recepcionista, "Carnes").get_json()["id"]
        ajena = _crear(client, token_admin, "Ajena", sede_id=sede_otra.id).get_json()["id"]
        for ids in ([a], [a, a, b], [a, b, ajena], [b, ajena]):
            r = client.patch(f"{BASE}/orden", headers=token_recepcionista, json={"ids": ids})
            assert r.status_code == 422 and r.get_json()["codigo"] == "ORDEN_INVALIDO"


# ------------------------------------------------------------------------------------------- eliminar
class TestEliminar:
    def test_sin_productos_se_elimina(self, client, session, token_recepcionista):
        cid = _crear(client, token_recepcionista, "Vacia").get_json()["id"]
        r = client.delete(f"{BASE}/{cid}", headers=token_recepcionista)
        assert r.status_code == 200 and r.get_json()["productos_movidos"] == 0
        assert session.get(Categoria, cid) is None

    def test_con_productos_sin_mover_a_se_impide_aunque_esten_inactivos(self, client, session, sede_demo, token_recepcionista):
        cid = _crear(client, token_recepcionista, "Con platos").get_json()["id"]
        _producto(session, sede_demo.id, cid, activo=False)
        r = client.delete(f"{BASE}/{cid}", headers=token_recepcionista)
        assert r.status_code == 409 and r.get_json()["codigo"] == "CATEGORIA_CON_PRODUCTOS"
        assert r.get_json()["detalles"] == [{"total_productos": 1}]
        session.expire_all()
        assert session.get(Categoria, cid) is not None

    def test_con_mover_a_traslada_los_productos_y_audita(self, client, session, sede_demo, token_recepcionista):
        origen = _crear(client, token_recepcionista, "Origen").get_json()["id"]
        destino = _crear(client, token_recepcionista, "Destino").get_json()["id"]
        p1, p2 = _producto(session, sede_demo.id, origen, "Uno"), _producto(session, sede_demo.id, origen, "Dos", activo=False)
        Auditoria.query.delete()
        r = client.delete(f"{BASE}/{origen}?mover_a={destino}", headers=token_recepcionista)
        assert r.status_code == 200 and r.get_json()["productos_movidos"] == 2 and r.get_json()["movidos_a"] == destino
        session.expire_all()
        assert session.get(Categoria, origen) is None
        assert session.get(Producto, p1).categoria_id == destino and session.get(Producto, p2).categoria_id == destino
        fila = Auditoria.query.filter_by(entidad="categorias", accion="ELIMINAR").one()
        assert fila.datos_antes["productos_movidos"] == 2 and fila.datos_antes["movidos_a"] == destino and fila.sede_id == sede_demo.id

    def test_mover_a_si_misma_o_inexistente(self, client, session, sede_demo, token_recepcionista):
        cid = _crear(client, token_recepcionista, "Con platos").get_json()["id"]
        _producto(session, sede_demo.id, cid)
        mismo = client.delete(f"{BASE}/{cid}?mover_a={cid}", headers=token_recepcionista)
        assert mismo.status_code == 422 and mismo.get_json()["codigo"] == "DESTINO_INVALIDO"
        assert client.delete(f"{BASE}/{cid}?mover_a=99999", headers=token_recepcionista).status_code == 404

    def test_eliminar_invalida_la_cache(self, client, session, sede_demo, token_recepcionista):
        cid = _crear(client, token_recepcionista, "Efimera").get_json()["id"]
        assert "Efimera" in _nombres_carta(client, sede_demo.id)
        client.delete(f"{BASE}/{cid}", headers=token_recepcionista)
        assert "Efimera" not in _nombres_carta(client, sede_demo.id)


# ------------------------------------------------------------------------------------------- productos y auditoría
class TestProductosYAuditoria:
    def test_un_producto_solo_usa_categorias_de_su_sede(self, client, session, sede_demo, sede_otra, token_recepcionista, token_admin):
        propia = _crear(client, token_recepcionista, "Propia").get_json()["id"]
        ajena = _crear(client, token_admin, "Ajena", sede_id=sede_otra.id).get_json()["id"]
        ok = client.post("/api/platillos", headers=token_recepcionista, json={"nombre": "Plato", "precio": 12, "categoria_id": propia})
        assert ok.status_code == 201
        malo = client.post("/api/platillos", headers=token_recepcionista, json={"nombre": "Otro", "precio": 12, "categoria_id": ajena})
        assert malo.status_code == 404 and malo.get_json()["campo"] == "categoria_id"
        mover = client.put(f"/api/platillos/{ok.get_json()['id']}", headers=token_recepcionista, json={"categoria_id": ajena})
        assert mover.status_code == 404
        # SUPER_ADMIN tampoco puede cruzar sedes: la categoría debe ser la de la sede del producto.
        cruce = client.post("/api/platillos", headers=token_admin, json={"nombre": "Cruce", "precio": 12, "categoria_id": ajena, "sede_id": sede_demo.id})
        assert cruce.status_code == 404

    def test_crear_editar_ocultar_y_eliminar_quedan_en_la_auditoria_con_la_sede(self, client, sede_demo, token_recepcionista):
        cid = _crear(client, token_recepcionista, "Auditable").get_json()["id"]
        client.put(f"{BASE}/{cid}", headers=token_recepcionista, json={"nombre": "Renombrada"})
        client.put(f"{BASE}/{cid}", headers=token_recepcionista, json={"activo": False})
        client.delete(f"{BASE}/{cid}", headers=token_recepcionista)
        filas = Auditoria.query.filter_by(entidad="categorias", entidad_id=cid).order_by(Auditoria.id).all()
        assert [f.accion for f in filas] == ["CREAR", "EDITAR", "EDITAR", "ELIMINAR"]
        assert all(f.sede_id == sede_demo.id and f.usuario_id for f in filas)
        assert filas[1].datos_antes["nombre"] == "Auditable" and filas[1].datos_despues["nombre"] == "Renombrada"
        assert filas[2].datos_despues["activo"] is False

    def test_una_operacion_rechazada_no_se_audita(self, client, token_recepcionista, token_admin_sede2):
        cid = _crear(client, token_recepcionista, "Privada").get_json()["id"]
        Auditoria.query.delete()
        client.put(f"{BASE}/{cid}", headers=token_admin_sede2, json={"nombre": "Xx"})
        assert Auditoria.query.count() == 0


# ------------------------------------------------------------------------------------------- sedes nuevas y seed
class TestSedesNuevasYSeed:
    def test_una_sede_nueva_nace_con_las_siete_categorias_en_orden(self, client, token_admin):
        r = client.post("/api/sedes", headers=token_admin, json={
            "nombre": "Sede Nueva", "direccion": "Jr. Nuevo 1", "hora_apertura": "11:00", "hora_cierre": "22:00"})
        assert r.status_code == 201
        carta = client.get(f"{BASE}?sede_id={r.get_json()['id']}", headers=token_admin).get_json()
        assert [c["nombre"] for c in carta] == list(CATEGORIAS_INICIALES) and [c["orden"] for c in carta] == list(range(1, 8))

    def test_sembrar_es_idempotente_y_completa_las_que_faltan(self, client, session, sede_demo):
        from app.modules.menu.bootstrap import crear_servicio_menu

        menu = crear_servicio_menu()
        assert menu.sembrar_categorias_iniciales(sede_demo.id) == 7
        assert menu.sembrar_categorias_iniciales(sede_demo.id) == 0
        Categoria.query.filter_by(sede_id=sede_demo.id, nombre="Chifas").delete()
        session.commit()
        assert menu.sembrar_categorias_iniciales(sede_demo.id) == 1

    def test_el_seed_crea_las_siete_en_cada_sede_sin_duplicar(self, app, session, sede_demo, sede_otra):
        import seed
        from app.models.sede import Sede

        sedes = Sede.query.all()
        seed.seed_categorias(sedes)
        seed.seed_categorias(sedes)
        for sede in sedes:
            assert Categoria.query.filter_by(sede_id=sede.id).count() == 7
