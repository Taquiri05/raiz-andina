"""Seguridad (B4): cargas típicas de inyección SQL y XSS contra entradas públicas y administrativas.

Criterios, todos medibles en SQLite: ninguna respuesta es un 500, la autenticación nunca se salta, no se pierden ni se
crean filas y el texto malicioso, si se guarda, se devuelve como dato (JSON) sin interpretarse.
"""
import pytest
from sqlalchemy import func, select

from app.extensions import db
from app.models.pedido import Pedido
from app.models.producto import Producto
from app.models.usuario import Usuario

PAYLOADS_SQL = [
    "' OR '1'='1' --",
    "' OR 1=1; --",
    "'; DROP TABLE usuarios; --",
    "1 UNION SELECT email, password_hash FROM usuarios --",
    "%' OR '%'='",
    "\" OR \"\"=\"",
]
PAYLOAD_XSS = "<script>alert(1)</script>"


def _filas():
    return tuple(db.session.scalar(select(func.count()).select_from(modelo)) for modelo in (Usuario, Pedido, Producto))


@pytest.mark.parametrize("payload", PAYLOADS_SQL)
def test_el_login_no_se_salta_con_inyeccion_sql(client, usuario_admin, payload):
    antes = _filas()
    for credenciales in ({"email": payload, "password": payload}, {"email": "admin@prueba.com", "password": payload}):
        respuesta = client.post("/api/auth/login", json=credenciales)
        assert respuesta.status_code in (400, 401, 422)
        assert "access_token" not in (respuesta.get_json() or {})
    assert _filas() == antes


@pytest.mark.parametrize("payload", PAYLOADS_SQL)
def test_las_consultas_publicas_con_texto_hostil_no_fallan_ni_filtran_datos(client, sede_demo, platillo_visible, payload):
    antes = _filas()
    rutas = [
        f"/api/pedidos/estado/{payload}",
        f"/api/takeaway/estado/{payload}",
        f"/api/reservas/codigo/{payload}",
        f"/api/categorias?sede_id={payload}",
        f"/api/platillos?categoria_id={payload}&sede_id={payload}&activo={payload}",
    ]
    for ruta in rutas:
        respuesta = client.get(ruta)
        assert respuesta.status_code < 500, ruta
        texto = respuesta.get_data(as_text=True)
        assert "password_hash" not in texto and "admin@prueba.com" not in texto, ruta
    assert _filas() == antes


@pytest.mark.parametrize("payload", PAYLOADS_SQL)
def test_los_filtros_administrativos_son_parametros_no_sql(client, token_admin, sede_demo, payload):
    antes = _filas()
    rutas = [
        f"/api/admin/pedidos?estado={payload}&estado_pago={payload}&fecha_desde={payload}&page={payload}",
        f"/api/admin/pedidos?sede_id={payload}&page_size={payload}",
        f"/api/pedidos?estado={payload}&fecha={payload}",
        f"/api/admin/alertas-demora?sede_id={payload}&page={payload}",
        f"/api/cuentas?estado={payload}",
        f"/api/reservas?fecha={payload}&estado={payload}",
        f"/api/admin/reservas/historial?fecha={payload}",
        f"/api/admin/takeaway/historial?fecha={payload}",
        f"/api/admin/auditoria?fecha_desde={payload}&entidad={payload}&usuario_id={payload}",
        f"/api/inventario/movimientos?fecha_desde={payload}&tipo={payload}&insumo_id={payload}",
    ]
    for ruta in rutas:
        respuesta = client.get(ruta, headers=token_admin)
        assert respuesta.status_code < 500, ruta
        assert "password_hash" not in respuesta.get_data(as_text=True), ruta
    assert _filas() == antes


def test_el_texto_con_html_se_guarda_y_se_devuelve_como_dato(client, token_admin, categoria_pollos, sede_demo):
    respuesta = client.post(
        "/api/platillos", headers=token_admin,
        json={"nombre": PAYLOAD_XSS, "precio": 12.5, "categoria_id": categoria_pollos.id, "sede_id": sede_demo.id},
    )
    assert respuesta.status_code < 500
    if respuesta.status_code == 201:
        # Se devuelve como JSON (application/json): nunca como HTML ejecutable.
        assert respuesta.mimetype == "application/json"
        assert respuesta.get_json()["nombre"] == PAYLOAD_XSS


def test_las_cabeceras_de_la_api_no_se_interpretan_como_html(client):
    respuesta = client.get("/api/health")
    assert respuesta.mimetype == "application/json"


def test_un_cuerpo_json_con_tipos_inesperados_no_provoca_un_500(client, usuario_admin):
    for cuerpo in ({"email": ["a"], "password": {"x": 1}}, {"email": None, "password": None}, [], "texto", 7):
        respuesta = client.post("/api/auth/login", json=cuerpo)
        assert respuesta.status_code in (400, 401, 415, 422), cuerpo


def test_una_fecha_invalida_es_un_422_con_codigo_y_no_un_500(client, token_admin):
    for ruta in ("/api/admin/pedidos?fecha_desde=ayer", "/api/admin/takeaway/historial?fecha=32-13-2026",
                 "/api/admin/reservas/historial?fecha=x", "/api/reservas?fecha=x", "/api/takeaway?fecha=x"):
        respuesta = client.get(ruta, headers=token_admin)
        assert respuesta.status_code == 422, ruta
        assert respuesta.get_json() == {"error": "La fecha debe tener el formato AAAA-MM-DD.", "codigo": "FECHA_INVALIDA"}
