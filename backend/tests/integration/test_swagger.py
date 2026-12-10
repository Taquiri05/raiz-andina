"""Documentación OpenAPI (IS-488): /apidocs y /apispec.json."""
import re
from datetime import time

import pytest
from flask_jwt_extended import create_access_token
from jsonschema import Draft4Validator
from openapi_spec_validator import OpenAPIV30SpecValidator, validate

from app import create_app
from app.extensions import db
from app.models.sede import Sede
from app.models.usuario import Usuario
from config import config

# (ruta tal como la publica OpenAPI, método) de los endpoints documentados en la etapa 1.
ENDPOINTS_DOCUMENTADOS = [
    ("/api/chatbot/estado", "get"),
    ("/api/chatbot/conversacion", "post"),
    ("/api/auth/login", "post"),
    ("/api/auth/refresh", "post"),
    ("/api/auth/perfil", "get"),
    ("/api/categorias", "get"),
    ("/api/platillos", "get"),
    ("/api/pedidos", "post"),
    ("/api/pedidos/estado/{codigo}", "get"),
    ("/api/pedidos/{pedido_id}/estado", "patch"),
    ("/api/pedidos/mis-pedidos", "get"),
    ("/api/pedidos/{pedido_id}/pagos", "post"),
    ("/api/pedidos/{pedido_id}/pagos/instrucciones", "get"),
    ("/api/webhooks/mercadopago", "post"),
]

# Etapa 2, bloque 1: autenticación y usuarios. El tercer valor indica si exige token.
ENDPOINTS_BLOQUE_1 = [
    ("/api/auth/registro", "post", False),
    ("/api/auth/recuperar", "post", False),
    ("/api/auth/restablecer", "post", False),
    ("/api/auth/logout", "post", True),
    ("/api/auth/cambiar-password", "put", True),
    ("/api/usuarios", "get", True),
    ("/api/usuarios", "post", True),
    ("/api/usuarios/{usuario_id}", "get", True),
    ("/api/usuarios/{usuario_id}", "put", True),
    ("/api/usuarios/{usuario_id}/estado", "patch", True),
    ("/api/usuarios/{usuario_id}/sede", "post", True),
    ("/api/usuarios/{usuario_id}/restablecer-password", "post", True),
]
ENDPOINTS_DOCUMENTADOS += [(ruta, metodo) for ruta, metodo, _ in ENDPOINTS_BLOQUE_1]
# Etapa 2, bloques 2 en adelante: (ruta, método, seguridad).
PUBLICA, TOKEN, OPCIONAL = "publica", "token", "opcional"
ENDPOINTS_ETAPA_2 = [
    # bloque 2
    ("/api/admin/categorias", "get", TOKEN),
    ("/api/admin/categorias", "post", TOKEN),
    ("/api/admin/categorias/orden", "patch", TOKEN),
    ("/api/admin/categorias/{categoria_id}", "delete", TOKEN),
    ("/api/admin/categorias/{categoria_id}", "put", TOKEN),
    ("/api/carta/cache-metricas", "get", TOKEN),
    ("/api/categorias", "post", TOKEN),
    ("/api/categorias/{categoria_id}", "delete", TOKEN),
    ("/api/categorias/{categoria_id}", "put", TOKEN),
    ("/api/platillos", "post", TOKEN),
    ("/api/platillos/{platillo_id}", "put", TOKEN),
    ("/api/platillos/{platillo_id}/agotado", "patch", TOKEN),
    ("/api/platillos/{platillo_id}/estado", "patch", TOKEN),
    ("/api/platillos/{platillo_id}/etiquetas", "put", TOKEN),
    ("/api/platillos/{platillo_id}/imagen", "post", TOKEN),
    # bloque 3
    ("/api/admin/recomendado-del-dia", "delete", TOKEN),
    ("/api/admin/recomendado-del-dia", "put", TOKEN),
    ("/api/calificaciones/mias", "get", TOKEN),
    ("/api/favoritos", "get", TOKEN),
    ("/api/favoritos/{producto_id}", "delete", TOKEN),
    ("/api/favoritos/{producto_id}", "put", TOKEN),
    ("/api/platillos/{platillo_id}/calificacion", "put", TOKEN),
    ("/api/recomendado-del-dia", "get", PUBLICA),
    # bloque 4
    ("/api/inventario/catalogo", "get", TOKEN),
    ("/api/inventario/desde-carta", "post", TOKEN),
    ("/api/inventario/desde-carta/productos", "get", TOKEN),
    ("/api/inventario/insumos", "get", TOKEN),
    ("/api/inventario/insumos", "post", TOKEN),
    ("/api/inventario/insumos/lote", "post", TOKEN),
    ("/api/inventario/insumos/{insumo_id}", "put", TOKEN),
    ("/api/inventario/insumos/{insumo_id}/ajustes", "post", TOKEN),
    ("/api/inventario/insumos/{insumo_id}/reactivar", "post", TOKEN),
    ("/api/inventario/insumos/{insumo_id}/reposiciones", "post", TOKEN),
    ("/api/inventario/kardex/excel", "get", TOKEN),
    ("/api/inventario/movimientos", "get", TOKEN),
    ("/api/inventario/movimientos/resumen", "get", TOKEN),
    ("/api/inventario/productos/{producto_id}/receta", "get", TOKEN),
    ("/api/inventario/productos/{producto_id}/receta", "put", TOKEN),
    # bloque 5
    ("/api/reservas", "get", TOKEN),
    ("/api/reservas", "post", OPCIONAL),
    ("/api/reservas/agenda", "get", TOKEN),
    ("/api/reservas/cancelar", "post", OPCIONAL),
    ("/api/reservas/codigo/{codigo}", "get", OPCIONAL),
    ("/api/reservas/codigo/{codigo}/cancelar", "post", OPCIONAL),
    ("/api/reservas/disponibilidad", "get", PUBLICA),
    ("/api/reservas/mis-reservas", "get", TOKEN),
    ("/api/reservas/{reserva_id}", "get", TOKEN),
    ("/api/reservas/{reserva_id}/asistio", "post", TOKEN),
    ("/api/reservas/{reserva_id}/estado", "patch", TOKEN),
    ("/api/reservas/{reserva_id}/no-show", "post", TOKEN),
    # bloque 6
    ("/api/admin/alertas-demora", "get", TOKEN),
    ("/api/admin/auditoria", "get", TOKEN),
    ("/api/admin/dashboard", "get", TOKEN),
    ("/api/admin/pedidos", "get", TOKEN),
    ("/api/admin/pedidos/{pedido_id}", "get", TOKEN),
    ("/api/admin/reportes/ventas", "get", TOKEN),
    ("/api/admin/reportes/ventas/exportar", "get", TOKEN),
    ("/api/admin/reportes/ventas/exportar/solicitudes", "post", TOKEN),
    ("/api/admin/reportes/ventas/exportar/solicitudes/{solicitud_id}", "get", TOKEN),
    ("/api/admin/reportes/ventas/exportar/solicitudes/{solicitud_id}/descargar", "get", TOKEN),
    ("/api/admin/reservas/historial", "get", TOKEN),
    ("/api/admin/takeaway/historial", "get", TOKEN),
    ("/api/cocina/pedidos", "get", TOKEN),
    # bloque 7
    ("/api/admin/configuracion", "get", TOKEN),
    ("/api/admin/configuracion", "put", TOKEN),
    ("/api/admin/parametros", "get", TOKEN),
    ("/api/admin/parametros/{parametro_id}", "put", TOKEN),
    ("/api/sedes", "get", PUBLICA),
    ("/api/sedes", "post", TOKEN),
    ("/api/sedes/admin", "get", TOKEN),
    ("/api/sedes/{sede_id}", "put", TOKEN),
    ("/api/sedes/{sede_id}/estado", "patch", TOKEN),
    ("/api/sedes/{sede_id}/portadas", "get", TOKEN),
    ("/api/sedes/{sede_id}/portadas", "post", TOKEN),
    ("/api/sedes/{sede_id}/portadas/orden", "patch", TOKEN),
    ("/api/sedes/{sede_id}/portadas/{portada_id}", "delete", TOKEN),
    # bloque 8
    ("/api/cuentas", "get", TOKEN),
    ("/api/cuentas", "post", TOKEN),
    ("/api/cuentas/{cuenta_id}", "get", TOKEN),
    ("/api/cuentas/{cuenta_id}/cierre", "post", TOKEN),
    ("/api/cuentas/{cuenta_id}/pedidos", "post", TOKEN),
    ("/api/mesas", "get", TOKEN),
    ("/api/mesas", "post", TOKEN),
    ("/api/mesas/salon", "get", TOKEN),
    ("/api/mesas/{mesa_id}", "put", TOKEN),
    ("/api/mesas/{mesa_id}/estado", "patch", TOKEN),
    ("/api/mesas/{mesa_id}/liberar", "post", TOKEN),
    ("/api/pedidos/{pedido_id}/cancelar", "post", TOKEN),
    ("/api/pedidos/{pedido_id}/enviar-cocina", "post", TOKEN),
    # bloque 9
    ("/api/admin/fidelizacion/catalogo", "get", TOKEN),
    ("/api/admin/fidelizacion/catalogo", "post", TOKEN),
    ("/api/admin/fidelizacion/catalogo/{catalogo_id}", "put", TOKEN),
    ("/api/admin/fidelizacion/catalogo/{catalogo_id}/estado", "patch", TOKEN),
    ("/api/admin/fidelizacion/niveles", "get", TOKEN),
    ("/api/admin/fidelizacion/niveles", "put", TOKEN),
    ("/api/fidelizacion/canjes", "post", TOKEN),
    ("/api/fidelizacion/catalogo", "get", TOKEN),
    ("/api/fidelizacion/cupones", "get", TOKEN),
    ("/api/fidelizacion/cupones/validar", "post", TOKEN),
    ("/api/fidelizacion/mi-cuenta", "get", TOKEN),
    ("/api/fidelizacion/movimientos", "get", TOKEN),
    ("/api/pedidos/{pedido_id}/comprobante", "get", OPCIONAL),
    ("/api/pedidos/{pedido_id}/comprobante.pdf", "get", OPCIONAL),
    # bloque 10
    ("/api/admin/pagos/{pago_id}/devolucion-manual", "post", TOKEN),
    ("/api/admin/pagos/{pago_id}/reembolso", "post", TOKEN),
    ("/api/pedidos/{pedido_id}/cancelar-cliente", "post", OPCIONAL),
    ("/api/pedidos/{pedido_id}/repetir", "get", TOKEN),
    ("/api/reservas/lista-espera", "post", OPCIONAL),
    ("/api/reservas/lista-espera/mias", "get", TOKEN),
    ("/api/reservas/lista-espera/{entrada_id}", "get", OPCIONAL),
    ("/api/reservas/lista-espera/{entrada_id}/cancelar", "post", OPCIONAL),
    ("/api/takeaway", "get", TOKEN),
    ("/api/takeaway", "post", OPCIONAL),
    ("/api/takeaway/estado/{codigo}", "get", OPCIONAL),
    ("/api/takeaway/{pedido_id}", "get", TOKEN),
    ("/api/takeaway/{pedido_id}/estado", "patch", TOKEN),
    # bloque 11
    ("/api/dev/alertas-demora/ejecutar", "post", PUBLICA),
    ("/api/dev/correos/ultimo", "get", PUBLICA),
    ("/api/dev/pedidos/{pedido_id}/confirmar-pago", "post", PUBLICA),
    ("/api/dev/pedidos/{pedido_id}/envejecer", "post", PUBLICA),
    ("/api/health", "get", PUBLICA),
    ("/api/health/live", "get", PUBLICA),
    ("/api/health/ready", "get", PUBLICA),
    # <fin-bloques>
]
ENDPOINTS_DOCUMENTADOS += [(ruta, metodo) for ruta, metodo, _ in ENDPOINTS_ETAPA_2]
ROLES = ("SUPER_ADMIN", "ADMIN_SEDE", "COCINA", "MOZO", "CLIENTE")
METODOS = {"get", "post", "put", "patch", "delete"}


def _operaciones(especificacion):
    for ruta, item in especificacion["paths"].items():
        for metodo, operacion in item.items():
            if metodo in METODOS:
                yield ruta, metodo, operacion


def _nodos(valor):
    if isinstance(valor, dict):
        yield valor
        for hijo in valor.values():
            yield from _nodos(hijo)
    elif isinstance(valor, list):
        for hijo in valor:
            yield from _nodos(hijo)


def _resolver(especificacion, referencia):
    assert referencia.startswith("#/"), f"referencia externa: {referencia}"
    nodo = especificacion
    for parte in referencia[2:].split("/"):
        assert parte in nodo, f"referencia rota: {referencia}"
        nodo = nodo[parte]
    return nodo


def _a_json_schema(especificacion, esquema):
    """Esquema OpenAPI 3.0 -> JSON Schema: resuelve $ref y traduce nullable."""
    if isinstance(esquema, list):
        return [_a_json_schema(especificacion, e) for e in esquema]
    if not isinstance(esquema, dict):
        return esquema
    if "$ref" in esquema:
        return _a_json_schema(especificacion, _resolver(especificacion, esquema["$ref"]))
    salida = {k: _a_json_schema(especificacion, v) for k, v in esquema.items() if k not in ("nullable", "example")}
    if esquema.get("nullable"):
        return {"anyOf": [salida, {"type": "null"}]}
    return salida


@pytest.fixture(scope="module")
def especificacion():
    """Se genera una sola vez por módulo: flasgger relee todos los YAML en cada petición."""
    respuesta = create_app("testing").test_client().get("/apispec.json")
    assert respuesta.status_code == 200
    return respuesta.get_json()

def test_apidocs_responde_200_sin_autenticacion(client):
    assert client.get("/apidocs/").status_code == 200


def test_apispec_es_json_valido_con_titulo_y_esquema_bearer(especificacion):
    assert "openapi" in especificacion or "swagger" in especificacion
    assert especificacion["info"]["title"] == "Raiz Andina API"
    assert especificacion["info"]["version"]
    esquema = especificacion["components"]["securitySchemes"]["BearerAuth"]
    assert esquema["type"] == "http"
    assert esquema["scheme"] == "bearer"
    assert esquema["bearerFormat"] == "JWT"


@pytest.mark.parametrize("ruta,metodo", ENDPOINTS_DOCUMENTADOS)
def test_endpoint_documentado_aparece_en_paths(especificacion, ruta, metodo):
    assert ruta in especificacion["paths"], f"{ruta} no está en paths"
    operacion = especificacion["paths"][ruta][metodo]
    assert operacion["summary"]
    assert operacion["tags"]
    assert operacion["responses"]


def test_rutas_protegidas_declaran_seguridad_bearer(especificacion):
    for ruta, metodo in [
        ("/api/auth/refresh", "post"),
        ("/api/auth/perfil", "get"),
        ("/api/pedidos/{pedido_id}/estado", "patch"),
        ("/api/pedidos/mis-pedidos", "get"),
    ]:
        assert {"BearerAuth": []} in especificacion["paths"][ruta][metodo]["security"]


def test_con_swagger_desactivado_no_existen_apidocs_ni_apispec(monkeypatch):
    monkeypatch.setattr(config["testing"], "SWAGGER_ENABLED", False)
    aplicacion = create_app("testing")
    cliente = aplicacion.test_client()
    assert cliente.get("/apidocs/").status_code == 404
    assert cliente.get("/apispec.json").status_code == 404


@pytest.mark.parametrize("ruta,metodo,protegida", ENDPOINTS_BLOQUE_1)
def test_bloque_1_declara_seguridad_y_respuestas(especificacion, ruta, metodo, protegida):
    operacion = especificacion["paths"][ruta][metodo]
    assert operacion["description"]
    assert bool(operacion.get("security")) is protegida
    respuestas = operacion["responses"]
    assert ("401" in respuestas) is protegida
    if ruta.startswith("/api/usuarios"):
        assert "403" in respuestas and "SUPER_ADMIN" in operacion["description"]


def test_especificacion_es_openapi_3_estructuralmente_valida(especificacion):
    """Comprobación propia (no hay validador OpenAPI instalado): estructura, referencias, parámetros y esquemas."""
    assert re.fullmatch(r"3\.0\.\d+", especificacion["openapi"])
    for nodo in _nodos(especificacion):
        if "$ref" in nodo:
            _resolver(especificacion, nodo["$ref"])
    etiquetas = {t["name"] for t in especificacion["tags"]}
    for ruta, metodo, operacion in _operaciones(especificacion):
        donde = f"{metodo.upper()} {ruta}"
        assert ruta.startswith("/"), donde
        assert set(operacion["tags"]) <= etiquetas, donde
        en_ruta = {p["name"] for p in operacion.get("parameters", []) if p["in"] == "path"}
        assert en_ruta == set(re.findall(r"{(\w+)}", ruta)), donde
        for parametro in operacion.get("parameters", []):
            assert parametro["in"] in {"path", "query", "header", "cookie"} and "schema" in parametro, donde
            if parametro["in"] == "path":
                assert parametro["required"] is True, donde
        for codigo, respuesta in operacion["responses"].items():
            assert re.fullmatch(r"[1-5]\d\d|default", codigo), donde
            if "$ref" in respuesta:
                respuesta = _resolver(especificacion, respuesta["$ref"])
            assert respuesta.get("description"), f"{donde} {codigo} sin descripción"
    for nodo in _nodos(especificacion):
        if isinstance(nodo.get("schema"), dict):
            Draft4Validator.check_schema(_a_json_schema(especificacion, nodo["schema"]))


def test_ningun_ejemplo_viola_su_esquema(especificacion):
    revisados = 0
    for ruta, metodo, operacion in _operaciones(especificacion):
        contenedores = [operacion["requestBody"]] if "requestBody" in operacion else []
        for respuesta in operacion["responses"].values():
            if "$ref" in respuesta:
                respuesta = _resolver(especificacion, respuesta["$ref"])
            contenedores.append(respuesta)
        for contenedor in contenedores:
            medio = contenedor.get("content", {}).get("application/json")
            if medio is None:
                continue
            ejemplos = [e["value"] for e in medio.get("examples", {}).values()]
            if "example" in medio:
                ejemplos.append(medio["example"])
            assert ejemplos, f"{metodo.upper()} {ruta}: contenido sin ejemplo"
            validador = Draft4Validator(_a_json_schema(especificacion, medio["schema"]))
            for ejemplo in ejemplos:
                assert not list(validador.iter_errors(ejemplo)), f"{metodo.upper()} {ruta}: {ejemplo}"
                revisados += 1
    assert revisados > 50


def test_ninguna_ruta_documentada_falta_en_el_codigo(app, especificacion):
    reales = {
        (re.sub(r"<(?:[^:<>]+:)?([^<>]+)>", r"{\1}", regla.rule), metodo.lower())
        for regla in app.url_map.iter_rules()
        for metodo in regla.methods
    }
    documentadas = {(ruta, metodo) for ruta, metodo, _ in _operaciones(especificacion)}
    assert documentadas - reales == set()
    # Y la lista de las pruebas coincide exactamente con lo publicado.
    assert documentadas == set(ENDPOINTS_DOCUMENTADOS)


def test_especificacion_cumple_la_norma_openapi_3_0(especificacion):
    validate(especificacion, cls=OpenAPIV30SpecValidator)


@pytest.mark.parametrize("ruta,metodo,seguridad", ENDPOINTS_ETAPA_2)
def test_etapa_2_declara_seguridad_y_respuestas(especificacion, ruta, metodo, seguridad):
    operacion = especificacion["paths"][ruta][metodo]
    assert operacion["summary"] and operacion["description"] and operacion["tags"]
    declarada = operacion.get("security")
    esperada = {PUBLICA: None, TOKEN: [{"BearerAuth": []}], OPCIONAL: [{}, {"BearerAuth": []}]}[seguridad]
    assert declarada == esperada
    respuestas = operacion["responses"]
    assert any(codigo.startswith("2") for codigo in respuestas)
    assert ("401" in respuestas) or seguridad == PUBLICA


@pytest.fixture()
def tokens(app):
    """Una cuenta activa por rol, con datos ficticios."""
    sede = Sede(nombre="Sede Ficticia", direccion="Jr. Ficticio 123", telefono="066312345", hora_apertura=time(11, 0), hora_cierre=time(22, 0), activa=True)
    db.session.add(sede)
    db.session.flush()
    resultado = {}
    for rol in ROLES:
        sede_id = sede.id if rol in ("ADMIN_SEDE", "COCINA", "MOZO") else None
        usuario = Usuario(nombre=f"Prueba {rol}", email=f"{rol.lower()}@ejemplo.invalid", rol=rol, sede_id=sede_id, activo=True)
        usuario.password_hash = "sin-uso"  # solo se usan sus tokens; bcrypt haría lenta la prueba
        db.session.add(usuario)
        db.session.flush()
        claims = {"user_id": usuario.id, "email": usuario.email, "rol": rol, "sede_id": sede_id}
        resultado[rol] = create_access_token(identity=str(usuario.id), additional_claims=claims)
    db.session.commit()
    return resultado


@pytest.mark.parametrize("ruta,metodo,seguridad", ENDPOINTS_ETAPA_2 + [(r, m, TOKEN if p else PUBLICA) for r, m, p in ENDPOINTS_BLOQUE_1])
def test_respuestas_reales_estan_documentadas(app, client, tokens, especificacion, ruta, metodo, seguridad):
    """Llama a la operación sin token, con token inválido y con cada rol (identificadores inexistentes, cuerpo vacío):
    el estado debe estar documentado, el JSON cumplir su esquema y la seguridad declarada coincidir con la real."""
    operacion = especificacion["paths"][ruta][metodo]
    url = re.sub(r"{codigo}", "RAIZ-ZZZZZZ", ruta)
    url = re.sub(r"{[^}]+}", "999999", url)
    casos = [("anonimo", {}), ("token_invalido", {"Authorization": "Bearer no-es-un-token"})]
    casos += [(rol, {"Authorization": f"Bearer {token}"}) for rol, token in tokens.items()]
    cuerpo = {"json": {}} if metodo in ("post", "put", "patch") else {}
    for nombre, cabeceras in casos:
        db.session.rollback()
        respuesta = getattr(client, metodo)(url, headers=cabeceras, **cuerpo)
        donde = f"{metodo.upper()} {ruta} como {nombre}: {respuesta.status_code}"
        documentada = operacion["responses"].get(str(respuesta.status_code))
        assert documentada is not None, f"{donde} sin documentar: {respuesta.get_data(as_text=True)[:200]}"
        if "$ref" in documentada:
            documentada = _resolver(especificacion, documentada["$ref"])
        medio = documentada.get("content", {}).get("application/json")
        if respuesta.is_json:
            assert medio is not None, f"{donde}: respondió JSON y no está documentado"
            errores = list(Draft4Validator(_a_json_schema(especificacion, medio["schema"])).iter_errors(respuesta.get_json()))
            assert not errores, f"{donde}: {errores[0].message[:300]}"
        if nombre == "anonimo" and seguridad == TOKEN:
            assert respuesta.status_code == 401, f"{donde}: declarada con token"
        if nombre == "anonimo" and seguridad == PUBLICA:
            assert respuesta.status_code != 401 or "security" in operacion or ruta.startswith("/api/auth/") or "mercadopago" in ruta, donde


def test_no_queda_ninguna_ruta_sin_documentar(app, especificacion):
    reales = {
        (re.sub(r"<(?:[^:<>]+:)?([^<>]+)>", r"{\1}", regla.rule), metodo.lower())
        for regla in app.url_map.iter_rules()
        if regla.rule.startswith("/api/")
        for metodo in regla.methods - {"HEAD", "OPTIONS"}
    }
    documentadas = {(ruta, metodo) for ruta, metodo, _ in _operaciones(especificacion)}
    assert reales - documentadas == set()
