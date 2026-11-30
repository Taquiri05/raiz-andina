"""El borrado remoto en Cloudinary está apagado por defecto y las subidas no dependen de esa opción."""
import io
from pathlib import Path

import pytest
from werkzeug.datastructures import FileStorage

import config
from app.modules.menu.infrastructure import cloudinary_storage as almacen


@pytest.fixture
def borrados(monkeypatch):
    registro = []
    monkeypatch.setattr(almacen.cloudinary_uploader, "destroy", lambda public_id: registro.append(public_id))
    return registro


def test_la_configuracion_por_defecto_es_apagada(monkeypatch):
    monkeypatch.delenv("CLOUDINARY_ELIMINACION_REMOTA", raising=False)
    # Se evalúa la definición sin leer ningún .env: el valor por omisión del entorno es «0».
    fuente = Path(config.__file__).read_text(encoding="utf-8")
    assert 'os.getenv("CLOUDINARY_ELIMINACION_REMOTA", "0")' in fuente
    assert config.TestingConfig.CLOUDINARY_ELIMINACION_REMOTA is False


def test_apagado_por_defecto_conserva_la_imagen(app, borrados):
    almacen.eliminar_imagen("raiz-andina/productos/original")
    assert borrados == []


@pytest.mark.parametrize("valor", [None, "0", "1", 1])
def test_solo_el_booleano_verdadero_habilita(app, borrados, valor):
    app.config["CLOUDINARY_ELIMINACION_REMOTA"] = valor
    almacen.eliminar_imagen("raiz-andina/productos/original")
    assert borrados == []


def test_habilitado_borra_el_recurso_pedido(app, borrados):
    app.config["CLOUDINARY_ELIMINACION_REMOTA"] = True
    almacen.eliminar_imagen("raiz-andina/productos/propia")
    almacen.eliminar_imagen(None)
    assert borrados == ["raiz-andina/productos/propia"]


def test_sin_contexto_de_aplicacion_no_borra(borrados):
    almacen.eliminar_imagen("raiz-andina/productos/original")
    assert borrados == []


def test_la_subida_funciona_con_el_borrado_apagado_y_no_fija_public_id(app, monkeypatch):
    llamadas = []

    def subir(archivo, **opciones):
        llamadas.append(opciones)
        return {"secure_url": "https://cloudinary.test/n.jpg", "public_id": "raiz-andina/productos/nueva"}

    monkeypatch.setattr(almacen.cloudinary_uploader, "upload", subir)
    archivo = FileStorage(stream=io.BytesIO(b"datos"), filename="foto.jpg", content_type="image/jpeg")
    assert almacen.subir_imagen(archivo) == ("https://cloudinary.test/n.jpg", "raiz-andina/productos/nueva")
    # Sin public_id propio, Cloudinary genera uno nuevo y no reemplaza recursos existentes.
    assert llamadas == [{"folder": almacen.CARPETA}]
