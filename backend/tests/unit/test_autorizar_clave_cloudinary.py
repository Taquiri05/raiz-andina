"""Autorización de la clave restringida de Cloudinary, sin red: nunca borra ni sobrescribe."""
import pytest

from scripts import autorizar_clave_cloudinary as modulo


def _recurso(nombre, carpeta, version=1):
    return {"public_id": nombre, "asset_folder": carpeta, "version": version, "bytes": 10}


class _Nube:
    """Estado compartido: la clave restringida solo ve su carpeta después de recibir el rol."""

    def __init__(self, listado_general=True, sube=True, altera=False):
        self.recursos = {r["public_id"]: r for r in (
            _recurso("a", "raiz-andina/productos"), _recurso("b", "raiz-andina/portadas"), _recurso("s", "samples"))}
        self.rol, self.llamadas = False, []
        self.listado_general, self.sube, self.altera = listado_general, sube, altera


class _Cuenta(modulo.Cuenta):
    def __init__(self, nube_falsa, clave):
        self.nube, self.clave, self.estado = "demo", clave, nube_falsa

    def pedir(self, metodo, ruta, **opciones):
        self.estado.llamadas.append((self.clave, metodo, ruta, opciones))
        if ruta == "config":
            return {"settings": {"folder_mode": "dynamic"}}
        if ruta == "folders":
            return {"folders": [{"path": "raiz-andina", "external_id": "ext-1"}]}
        if ruta == "folder_operations/invite/ext-1":
            self.estado.rol = True
            return {"success": True}
        visibles = list(self.estado.recursos.values())
        if self.clave == "nueva":
            visibles = [r for r in visibles if self.estado.rol and r["asset_folder"].startswith("raiz-andina")]
            if ruta == "resources/image/upload" and not self.estado.listado_general:
                visibles = []
        if ruta == "resources/by_asset_folder":
            visibles = [r for r in visibles if r["asset_folder"] == opciones["params"]["asset_folder"]]
        return {"resources": [dict(r) for r in visibles]}

    def subir_prueba(self, identificador):
        if not self.estado.sube:
            raise modulo.ErrorCloudinary("subida rechazada")
        if self.estado.altera:
            self.estado.recursos["a"]["version"] = 2
        self.estado.recursos[identificador] = _recurso(identificador, modulo.CARPETA_PRUEBA)
        return {"public_id": identificador}


def _correr(estado, respuesta="APLICAR", previo=None):
    return modulo.ejecutar(_Cuenta(estado, "root"), _Cuenta(estado, "nueva"),
                           confirmar=lambda _texto: respuesta, previo=previo)


def test_asigna_contributor_solo_en_el_proyecto_y_cumple(capsys):
    estado = _Nube()
    assert _correr(estado, previo={"imagenes": {"a": [1, 10]}}) is True
    escrituras = [c for c in estado.llamadas if c[1] != "GET"]
    assert escrituras == [("root", "POST", "folder_operations/invite/ext-1", {"json": {
        "principal": {"id": "nueva", "type": "apiKey"}, "operation": "add",
        "roles": ["cld::role::folder::contributor"]}})]
    salida = capsys.readouterr().out
    assert "Lectura: 2 de 2" in salida and "[fuera  ] samples" in salida


def test_si_el_listado_general_no_responde_usa_las_carpetas():
    assert _correr(_Nube(listado_general=False)) is True


@pytest.mark.parametrize("estado", [_Nube(sube=False), _Nube(altera=True)])
def test_sin_subida_o_con_cambios_no_cumple(estado):
    assert _correr(estado) is False


def test_sin_confirmacion_no_escribe():
    estado = _Nube()
    with pytest.raises(modulo.ErrorCloudinary, match="no se cambió nada"):
        _correr(estado, respuesta="si")
    assert all(c[1] == "GET" for c in estado.llamadas)


def test_inventario_previo_con_faltantes_detiene_antes_de_escribir():
    estado = _Nube()
    with pytest.raises(modulo.ErrorCloudinary, match="no continuar"):
        _correr(estado, previo={"imagenes": {"desaparecida": [1, 1]}})
    assert all(c[1] == "GET" for c in estado.llamadas)


def test_misma_clave_se_rechaza():
    estado = _Nube()
    with pytest.raises(modulo.ErrorCloudinary, match="misma"):
        modulo.ejecutar(_Cuenta(estado, "root"), _Cuenta(estado, "root"), confirmar=lambda _t: "APLICAR")


def test_el_error_del_proveedor_no_muestra_las_credenciales():
    class _Respuesta:
        status_code = 401

        def json(self):
            return {"error": {"message": "clave-publica clave-secreta rechazadas"}}

    class _Sesion:
        def request(self, metodo, url, auth, **_):
            assert "clave" not in url and auth == ("clave-publica", "clave-secreta")
            return _Respuesta()

    cuenta = modulo.Cuenta("demo", "clave-publica", "clave-secreta", sesion=_Sesion())
    with pytest.raises(modulo.ErrorCloudinary) as error:
        cuenta.pedir("GET", "folders")
    assert "clave-secreta" not in str(error.value) and "clave-publica" not in str(error.value)


def test_la_subida_de_prueba_nunca_sobrescribe():
    llamadas = []
    cuenta = modulo.Cuenta("demo", "k", "s", sesion=object(),
                           subir=lambda *a, **k: llamadas.append(k) or {"public_id": "x"})
    cuenta.subir_prueba("verificacion-1")
    assert llamadas[0]["overwrite"] is False and llamadas[0]["public_id"] == "verificacion-1"
