"""Galería de portadas de la sede (Menú): permisos, límite de 5, validación de archivo, orden, auditoría y API pública."""
import io

import pytest

from app.models.auditoria import Auditoria
from app.models.sede import Sede
from app.models.sede_portada import SedePortada
from app.modules.menu.infrastructure.cloudinary_storage import TAMANO_MAXIMO_BYTES

RUTA = "/api/sedes/{}/portadas"


@pytest.fixture
def nube(monkeypatch):
    """Cloudinary simulado: registra subidas y eliminaciones; la validación de archivo sigue siendo la real."""
    registro = {"subidas": [], "eliminadas": [], "n": 0}
    from app.modules.menu.infrastructure import cloudinary_storage as almacen

    def subir(_self, archivo, carpeta=almacen.CARPETA):
        almacen.validar_archivo(archivo)
        registro["n"] += 1
        registro["subidas"].append(carpeta)
        return f"https://cloudinary.test/portada-{registro['n']}.jpg", f"{carpeta}/p{registro['n']}"

    monkeypatch.setattr(almacen.CloudinaryAlmacenamientoImagenes, "subir_imagen", subir)
    monkeypatch.setattr(almacen.CloudinaryAlmacenamientoImagenes, "eliminar_imagen", lambda _s, pid: registro["eliminadas"].append(pid))
    return registro


def _imagen(nombre="portada.jpg", tipo="image/jpeg", contenido=b"contenido-falso"):
    return {"imagen": (io.BytesIO(contenido), nombre, tipo)}


def _subir(client, sede_id, cabecera, **archivo):
    return client.post(RUTA.format(sede_id), headers=cabecera, data=archivo or _imagen(), content_type="multipart/form-data")


def _ids(respuesta):
    return [f["id"] for f in respuesta.get_json()]


class TestPermisos:
    def test_admin_de_la_sede_sube_y_la_api_publica_devuelve_la_lista_ordenada(self, client, sede_demo, token_recepcionista, nube):
        r = _subir(client, sede_demo.id, token_recepcionista)
        assert r.status_code == 201 and [f["orden"] for f in r.get_json()] == [1]
        assert nube["subidas"] == ["raiz-andina/portadas"]
        _subir(client, sede_demo.id, token_recepcionista)
        publica = [s for s in client.get("/api/sedes").get_json() if s["id"] == sede_demo.id][0]
        assert [f["orden"] for f in publica["portadas"]] == [1, 2]
        assert publica["portada_url"] == publica["portadas"][0]["url"]
        assert all(set(f) == {"id", "url", "orden"} for f in publica["portadas"])  # sin public_id

    def test_sede_sin_fotos_devuelve_lista_vacia_y_portada_null(self, client, sede_demo):
        publica = [s for s in client.get("/api/sedes").get_json() if s["id"] == sede_demo.id][0]
        assert publica["portadas"] == [] and publica["portada_url"] is None

    def test_super_admin_puede_con_cualquier_sede(self, client, sede_otra, token_admin, nube):
        assert _subir(client, sede_otra.id, token_admin).status_code == 201
        assert client.get(RUTA.format(sede_otra.id), headers=token_admin).status_code == 200

    def test_admin_de_otra_sede_recibe_404_uniforme_en_todo(self, client, session, sede_demo, token_recepcionista, token_admin_sede2, nube):
        foto = _ids(_subir(client, sede_demo.id, token_recepcionista))[0]
        respuestas = [
            client.get(RUTA.format(sede_demo.id), headers=token_admin_sede2),
            _subir(client, sede_demo.id, token_admin_sede2),
            client.patch(f"{RUTA.format(sede_demo.id)}/orden", headers=token_admin_sede2, json={"ids": [foto]}),
            client.delete(f"{RUTA.format(sede_demo.id)}/{foto}", headers=token_admin_sede2),
        ]
        for r in respuestas:
            assert r.status_code == 404 and r.get_json() == {"error": "Sede no encontrada.", "codigo": "SEDE_NO_ENCONTRADA"}
        assert len(nube["subidas"]) == 1  # solo la del dueño: la ajena ni llega a Cloudinary
        session.expire_all()
        assert SedePortada.query.filter_by(sede_id=sede_demo.id).count() == 1

    @pytest.mark.parametrize("rol", ["cliente", "cocina", "mozo"])
    def test_clientes_y_otros_roles_reciben_403(self, client, sede_demo, token_cliente, token_cocina, token_mozo, rol, nube):
        cabecera = {"cliente": token_cliente, "cocina": token_cocina, "mozo": token_mozo}[rol]
        assert _subir(client, sede_demo.id, cabecera).status_code == 403
        assert client.get(RUTA.format(sede_demo.id), headers=cabecera).status_code == 403
        assert client.delete(f"{RUTA.format(sede_demo.id)}/1", headers=cabecera).status_code == 403

    def test_sin_sesion_recibe_401(self, client, sede_demo, nube):
        assert client.post(RUTA.format(sede_demo.id), data=_imagen(), content_type="multipart/form-data").status_code == 401
        assert client.get(RUTA.format(sede_demo.id)).status_code == 401

    def test_sede_inexistente_da_404(self, client, token_admin, nube):
        assert _subir(client, 9999, token_admin).status_code == 404
        assert nube["subidas"] == []

    def test_una_foto_que_no_es_de_la_sede_da_404(self, client, sede_demo, sede_otra, token_recepcionista, token_admin, nube):
        ajena = _ids(_subir(client, sede_otra.id, token_admin))[0]
        r = client.delete(f"{RUTA.format(sede_demo.id)}/{ajena}", headers=token_recepcionista)
        assert r.status_code == 404 and r.get_json()["codigo"] == "PORTADA_NO_ENCONTRADA"


class TestLimiteYArchivo:
    def test_la_sexta_foto_da_409_sin_subir_nada(self, client, session, sede_demo, token_recepcionista, nube):
        for _ in range(5):
            assert _subir(client, sede_demo.id, token_recepcionista).status_code == 201
        r = _subir(client, sede_demo.id, token_recepcionista)
        assert r.status_code == 409 and r.get_json()["codigo"] == "LIMITE_PORTADAS" and "5" in r.get_json()["error"]
        assert len(nube["subidas"]) == 5  # la sexta no llegó a Cloudinary
        assert SedePortada.query.filter_by(sede_id=sede_demo.id).count() == 5

    def test_tras_quitar_una_se_puede_subir_otra(self, client, sede_demo, token_recepcionista, nube):
        ids = []
        for _ in range(5):
            ids = _ids(_subir(client, sede_demo.id, token_recepcionista))
        assert client.delete(f"{RUTA.format(sede_demo.id)}/{ids[0]}", headers=token_recepcionista).status_code == 200
        assert _subir(client, sede_demo.id, token_recepcionista).status_code == 201

    def test_carrera_en_el_limite_borra_la_imagen_subida(self, client, session, sede_demo, token_recepcionista, nube, monkeypatch):
        """Otra subida llena la galería entre la comprobación y el guardado: no queda una imagen huérfana."""
        from app.modules.sedes.infrastructure.repositories import RepositorioSedesSqlAlchemy

        for _ in range(4):
            _subir(client, sede_demo.id, token_recepcionista)
        original = RepositorioSedesSqlAlchemy.agregar_portada

        def llenar_antes(self, sede_id, url, public_id, maximo):
            original(self, sede_id, "https://cloudinary.test/otra.jpg", "otra", maximo)  # la «otra subida»
            return original(self, sede_id, url, public_id, maximo)

        monkeypatch.setattr(RepositorioSedesSqlAlchemy, "agregar_portada", llenar_antes)
        r = _subir(client, sede_demo.id, token_recepcionista)
        assert r.status_code == 409
        assert "raiz-andina/portadas/p5" in nube["eliminadas"]
        assert SedePortada.query.filter_by(sede_id=sede_demo.id).count() == 5

    def test_tipo_invalido(self, client, sede_demo, token_recepcionista, nube):
        r = _subir(client, sede_demo.id, token_recepcionista, **_imagen("a.txt", "text/plain"))
        assert r.status_code == 400
        assert r.get_json() == {"error": "Formato de imagen no válido. Use JPG, PNG o WebP.", "codigo": "IMAGEN_INVALIDA", "campo": "imagen"}
        assert nube["subidas"] == []

    def test_demasiado_grande(self, client, sede_demo, token_recepcionista, nube):
        r = _subir(client, sede_demo.id, token_recepcionista, **_imagen(contenido=b"0" * (TAMANO_MAXIMO_BYTES + 1)))
        assert r.status_code == 400 and r.get_json()["codigo"] == "IMAGEN_INVALIDA" and "5MB" in r.get_json()["error"]

    def test_sin_archivo(self, client, sede_demo, token_recepcionista, nube):
        r = client.post(RUTA.format(sede_demo.id), headers=token_recepcionista, data={}, content_type="multipart/form-data")
        assert r.status_code == 400 and r.get_json()["campo"] == "imagen"

    @pytest.mark.parametrize("tipo", ["image/png", "image/webp"])
    def test_png_y_webp_se_aceptan(self, client, sede_demo, token_recepcionista, nube, tipo):
        assert _subir(client, sede_demo.id, token_recepcionista, **_imagen("p.img", tipo)).status_code == 201


class TestOrdenQuitarYAuditoria:
    def _tres(self, client, sede_id, cabecera):
        ids = []
        for _ in range(3):
            ids = _ids(_subir(client, sede_id, cabecera))
        return ids

    def test_ordenar_cambia_la_lista_publica(self, client, sede_demo, token_recepcionista, nube):
        a, b, c = self._tres(client, sede_demo.id, token_recepcionista)
        r = client.patch(f"{RUTA.format(sede_demo.id)}/orden", headers=token_recepcionista, json={"ids": [c, a, b]})
        assert r.status_code == 200 and _ids(r) == [c, a, b] and [f["orden"] for f in r.get_json()] == [1, 2, 3]
        publica = [s for s in client.get("/api/sedes").get_json() if s["id"] == sede_demo.id][0]
        assert [f["id"] for f in publica["portadas"]] == [c, a, b] and publica["portada_url"] == publica["portadas"][0]["url"]

    def test_orden_incompleto_repetido_o_con_ajenas_da_422(self, client, sede_demo, sede_otra, token_recepcionista, token_admin, nube):
        a, b, c = self._tres(client, sede_demo.id, token_recepcionista)
        ajena = _ids(_subir(client, sede_otra.id, token_admin))[0]
        for ids in ([a], [a, a, b], [a, b, c, ajena], [a, b, ajena]):
            r = client.patch(f"{RUTA.format(sede_demo.id)}/orden", headers=token_recepcionista, json={"ids": ids})
            assert r.status_code == 422 and r.get_json()["codigo"] == "ORDEN_INVALIDO"
        assert client.patch(f"{RUTA.format(sede_demo.id)}/orden", headers=token_recepcionista, json={"ids": "x"}).status_code == 400

    def test_quitar_recompacta_el_orden_y_borra_la_imagen_en_la_nube(self, client, session, sede_demo, token_recepcionista, nube):
        a, b, c = self._tres(client, sede_demo.id, token_recepcionista)
        r = client.delete(f"{RUTA.format(sede_demo.id)}/{b}", headers=token_recepcionista)
        assert r.status_code == 200 and _ids(r) == [a, c] and [f["orden"] for f in r.get_json()] == [1, 2]
        assert nube["eliminadas"] == ["raiz-andina/portadas/p2"]
        session.expire_all()
        assert session.get(SedePortada, b) is None

    def test_un_error_de_cloudinary_al_borrar_no_revierte_el_cambio(self, client, session, sede_demo, token_recepcionista, nube, monkeypatch):
        a, b, _c = self._tres(client, sede_demo.id, token_recepcionista)
        from app.modules.menu.infrastructure import cloudinary_storage as almacen

        def falla(_s, pid):
            raise RuntimeError("cloudinary caído")

        monkeypatch.setattr(almacen.CloudinaryAlmacenamientoImagenes, "eliminar_imagen", falla)
        assert client.delete(f"{RUTA.format(sede_demo.id)}/{b}", headers=token_recepcionista).status_code == 200
        session.expire_all()
        assert session.get(SedePortada, b) is None

    def test_cada_cambio_queda_en_la_auditoria_sin_public_id_y_el_orden_sin_cambios_no(self, client, sede_demo, token_recepcionista, nube):
        a, b = _ids(_subir(client, sede_demo.id, token_recepcionista)), None
        ids = _ids(_subir(client, sede_demo.id, token_recepcionista))
        client.patch(f"{RUTA.format(sede_demo.id)}/orden", headers=token_recepcionista, json={"ids": ids})  # sin cambios
        client.patch(f"{RUTA.format(sede_demo.id)}/orden", headers=token_recepcionista, json={"ids": ids[::-1]})
        client.delete(f"{RUTA.format(sede_demo.id)}/{ids[0]}", headers=token_recepcionista)
        filas = Auditoria.query.filter_by(entidad="sedes", entidad_id=sede_demo.id).order_by(Auditoria.id).all()
        assert [f.accion for f in filas] == ["EDITAR"] * 4  # subir, subir, reordenar, quitar
        assert filas[0].datos_antes["portadas"] == [] and len(filas[0].datos_despues["portadas"]) == 1
        assert all(f.sede_id == sede_demo.id and f.usuario_id for f in filas)
        assert all("public_id" not in str(f.to_dict()) for f in filas)

    def test_una_operacion_rechazada_no_se_audita(self, client, sede_demo, token_recepcionista, token_admin_sede2, nube):
        _subir(client, sede_demo.id, token_recepcionista)
        Auditoria.query.delete()
        _subir(client, sede_demo.id, token_admin_sede2)
        assert Auditoria.query.count() == 0

    def test_la_sede_borrada_arrastra_sus_fotos(self, client, session, sede_otra, token_admin, nube):
        _subir(client, sede_otra.id, token_admin)
        sede = session.get(Sede, sede_otra.id)
        session.delete(sede)
        session.commit()
        assert SedePortada.query.filter_by(sede_id=sede_otra.id).count() == 0
