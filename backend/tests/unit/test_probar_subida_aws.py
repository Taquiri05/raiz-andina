"""La prueba de subida recorre la API real de la aplicación (Cloudinary simulado) y solo retira lo que agregó."""
from urllib.parse import urlsplit

import pytest

from app.models.sede_portada import SedePortada
from app.models.usuario import Usuario
from app.modules.menu.infrastructure import cloudinary_storage as almacen
from scripts import probar_subida_aws as prueba

BASE = prueba.BASES[0]
NUBE = "https://res.cloudinary.com/demo/image/upload/v1/"


class _Respuesta:
    def __init__(self, status_code, datos=None, contenido=b"", tipo="application/json"):
        self.status_code, self._datos, self.content = status_code, datos, contenido
        self.headers = {"Content-Type": tipo}

    def json(self):
        if self._datos is None:
            raise ValueError
        return self._datos


class _Sesion:
    """Envía las llamadas de la API al cliente de pruebas de Flask y simula la entrega pública de imágenes."""

    def __init__(self, cliente, recursos):
        self.cliente, self.recursos, self.llamadas = cliente, recursos, []

    def request(self, metodo, url, headers, timeout, allow_redirects, json=None, files=None):
        assert url.startswith(BASE) and allow_redirects is False
        ruta = url[len(BASE):]
        self.llamadas.append((metodo, urlsplit(ruta).path))
        opciones = {"headers": headers}
        if files:
            import io

            nombre, contenido, tipo = files["imagen"]
            opciones.update(data={"imagen": (io.BytesIO(contenido), nombre, tipo)}, content_type="multipart/form-data")
        elif json is not None:
            opciones["json"] = json
        if ruta == "/api/health/ready":
            return _Respuesta(200, {"status": "ok"})
        r = self.cliente.open(ruta, method=metodo, **opciones)
        return _Respuesta(r.status_code, r.get_json(silent=True))

    def get(self, url, timeout):
        contenido = self.recursos.get(url)
        return _Respuesta(404) if contenido is None else _Respuesta(200, contenido=contenido, tipo="image/png")


@pytest.fixture
def nube(monkeypatch):
    registro = {"recursos": {NUBE + "raiz-andina/portadas/original.png": b"original"}, "borradas": []}

    def subir(_self, archivo, carpeta=almacen.CARPETA):
        almacen.validar_archivo(archivo)
        url = f"{NUBE}{carpeta}/nueva.png"
        registro["recursos"][url] = archivo.stream.read()
        return url, f"{carpeta}/nueva"

    monkeypatch.setattr(almacen.CloudinaryAlmacenamientoImagenes, "subir_imagen", subir)
    monkeypatch.setattr(almacen.cloudinary_uploader, "destroy", lambda pid: registro["borradas"].append(pid))
    return registro


@pytest.fixture
def entorno(client, session, sede_demo, token_admin, nube):
    session.add(SedePortada(sede_id=sede_demo.id, url=NUBE + "raiz-andina/portadas/original.png",
                            public_id="raiz-andina/portadas/original", orden=1))
    admin = Usuario.query.filter_by(rol="SUPER_ADMIN").first()
    admin.set_password("Clave-de-prueba-123")
    session.commit()
    sesion = _Sesion(client, nube["recursos"])
    credenciales = {"email": admin.email, "password": "Clave-de-prueba-123"}
    return prueba.Api(BASE, sesion), credenciales, sede_demo.id, nube, sesion


def test_sube_comprueba_y_deja_la_galeria_como_estaba(entorno, session):
    api, credenciales, sede_id, nube, sesion = entorno
    resultado = prueba.ejecutar(api, credenciales, confirmar=lambda _t: "SUBIR", sede=sede_id)
    assert resultado["cumple"] is True, resultado
    assert resultado["imagenes_legibles"] == 1 and resultado["sesion_cerrada"] is True
    session.expire_all()
    assert [f.public_id for f in SedePortada.query.all()] == ["raiz-andina/portadas/original"]
    assert nube["borradas"] == []  # borrado remoto apagado: el recurso de prueba permanece
    assert [c for c in sesion.llamadas if c[0] == "DELETE"] == [
        ("DELETE", f"/api/sedes/{sede_id}/portadas/{resultado['portada_prueba']}")]
    assert "Clave-de-prueba-123" not in str(resultado) and credenciales["email"] not in str(resultado)


def test_sin_confirmacion_no_escribe(entorno):
    api, credenciales, sede_id, _nube, sesion = entorno
    with pytest.raises(prueba.PruebaError, match="no se escribió nada"):
        prueba.ejecutar(api, credenciales, confirmar=lambda _t: "no", sede=sede_id)
    assert {c for c in sesion.llamadas if c[0] != "GET"} == {("POST", "/api/auth/login"), ("POST", "/api/auth/logout")}


def test_si_falla_una_comprobacion_igual_retira_la_portada_de_prueba(entorno, session, monkeypatch):
    api, credenciales, sede_id, _nube, _sesion = entorno
    original = api.huella

    def _huella(url):
        if url.endswith("nueva.png"):
            raise prueba.PruebaError("fallo simulado")
        return original(url)

    monkeypatch.setattr(api, "huella", _huella)
    with pytest.raises(prueba.PruebaError, match="simulado"):
        prueba.ejecutar(api, credenciales, confirmar=lambda _t: "SUBIR", sede=sede_id)
    session.expire_all()
    assert SedePortada.query.count() == 1


def test_solo_admite_las_bases_del_proyecto():
    with pytest.raises(SystemExit):
        prueba.main(["--base", "https://otro.example.com"])
