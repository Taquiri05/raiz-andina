"""Paso 16: motor, retrofit, aislamiento de fallos y consulta inmutable."""
import io
from datetime import datetime

import pytest
from sqlalchemy import event, text

from app.extensions import db
from app.models import Auditoria, Categoria, Parametro, Pedido, Usuario
from app.services import auditoria_service


def filas():
    return Auditoria.query.order_by(Auditoria.id).all()


def test_motor_ip_sin_request_y_datos_seguros(app, usuario_admin, sede_demo):
    actor = Usuario.query.filter_by(rol="SUPER_ADMIN").one().id
    auditoria_service.registrar_auditoria(
        actor, sede_demo.id, "EDITAR", "usuarios", actor,
        {"nombre": "Antes", "password_hash": "secreto", "token": "secreto"},
        {"nombre": "Después", "password": "secreto"},
    )
    fila = filas()[0]
    assert fila.usuario_id == actor and fila.sede_id == sede_demo.id
    assert fila.ip is None
    assert fila.datos_antes == {"nombre": "Antes"}
    assert fila.datos_despues == {"nombre": "Después"}
    assert fila.created_at is not None


@pytest.mark.parametrize("fallo", ["insert", "serializacion", "logger"])
def test_fallo_auditoria_no_revierte_negocio(client, token_admin, sede_demo, monkeypatch, caplog, fallo):
    def romper(mapper, connection, target):
        raise RuntimeError("No debe filtrar datos sensibles")

    if fallo in ("insert", "logger"):
        event.listen(Auditoria, "before_insert", romper)
    else:
        monkeypatch.setitem(auditoria_service.CAMPOS, "categorias", None)
    if fallo == "logger":
        monkeypatch.setattr(auditoria_service.logger, "error", lambda *a: 1 / 0)
    try:
        respuesta = client.post("/api/categorias", headers=token_admin, json={"nombre": "Persiste", "sede_id": sede_demo.id})
        assert respuesta.status_code == 201
        db.session.expire_all()
        assert Categoria.query.filter_by(nombre="Persiste").one()
        assert filas() == []
        assert db.session.execute(text("SELECT 1")).scalar() == 1
        if fallo != "logger":
            assert "No se pudo registrar auditoría" in caplog.text
            assert "No debe filtrar datos sensibles" not in caplog.text
    finally:
        if fallo in ("insert", "logger"):
            event.remove(Auditoria, "before_insert", romper)


def test_cuentas_crear_editar_estado(client, token_admin, sede_demo):
    respuesta = client.post("/api/usuarios", headers=token_admin, json={
        "nombre": "Cuenta auditada", "email": "auditada@example.com",
        "password": "Password123!", "rol": "ADMIN_SEDE", "sede_id": sede_demo.id,
    })
    assert respuesta.status_code == 201
    uid = respuesta.json["id"]
    assert client.put(f"/api/usuarios/{uid}", headers=token_admin, json={"nombre": "Editada"}).status_code == 200
    assert client.patch(f"/api/usuarios/{uid}/estado", headers=token_admin, json={"activo": False, "confirmar_sin_admin": True}).status_code == 200
    registros = filas()
    assert [f.accion for f in registros] == ["CREAR", "EDITAR", "EDITAR"]
    assert all(f.entidad == "usuarios" and f.entidad_id == uid for f in registros)
    assert registros[1].datos_antes["nombre"] == "Cuenta auditada"
    assert registros[1].datos_despues["nombre"] == "Editada"
    assert registros[2].datos_despues["activo"] is False
    assert all("password" not in str(f.to_dict()) for f in registros)
    assert registros[0].ip == "127.0.0.1"


def test_categorias_crear_editar_eliminar(client, token_recepcionista, sede_demo):
    respuesta = client.post("/api/categorias", headers=token_recepcionista, json={"nombre": "Auditable"})
    assert respuesta.status_code == 201
    cid = respuesta.json["id"]
    assert client.put(f"/api/categorias/{cid}", headers=token_recepcionista, json={"nombre": "Nueva"}).status_code == 200
    assert client.delete(f"/api/categorias/{cid}", headers=token_recepcionista).status_code == 200
    registros = filas()
    assert [f.accion for f in registros] == ["CREAR", "EDITAR", "ELIMINAR"]
    assert all(f.sede_id == sede_demo.id and f.entidad == "categorias" for f in registros)
    assert registros[-1].datos_antes["nombre"] == "Nueva"
    assert registros[-1].datos_despues is None


def test_productos_todas_las_ediciones(client, token_recepcionista, categoria_pollos, sede_demo, monkeypatch):
    respuesta = client.post("/api/platillos", headers=token_recepcionista, json={
        "nombre": "Producto auditado", "precio": 20, "categoria_id": categoria_pollos.id,
    })
    assert respuesta.status_code == 201
    pid = respuesta.json["id"]
    assert client.put(f"/api/platillos/{pid}", headers=token_recepcionista, json={"precio": 25}).status_code == 200
    assert client.patch(f"/api/platillos/{pid}/estado", headers=token_recepcionista, json={"activo": False}).status_code == 200
    assert client.patch(f"/api/platillos/{pid}/agotado", headers=token_recepcionista, json={"agotado_manual": True}).status_code == 200
    monkeypatch.setattr("app.modules.menu.infrastructure.cloudinary_storage.CloudinaryAlmacenamientoImagenes.subir_imagen", lambda _self, f: ("https://example.com/foto.jpg", "foto"))
    assert client.post(f"/api/platillos/{pid}/imagen", headers=token_recepcionista,
                       data={"imagen": (io.BytesIO(b"foto"), "foto.jpg")}).status_code == 200
    registros = filas()
    assert len(registros) == 5
    assert all(f.entidad == "productos" and f.sede_id == sede_demo.id for f in registros)
    assert registros[1].datos_antes["precio"] == 20
    assert registros[1].datos_despues["precio"] == 25
    assert registros[-1].datos_despues["imagen_url"] == "https://example.com/foto.jpg"


def test_sedes_crear_editar_estado(client, token_admin):
    respuesta = client.post("/api/sedes", headers=token_admin, json={
        "nombre": "Auditada", "direccion": "Jr. Auditoría 123", "hora_apertura": "10:00", "hora_cierre": "22:00",
    })
    assert respuesta.status_code == 201
    sid = respuesta.json["id"]
    assert client.put(f"/api/sedes/{sid}", headers=token_admin, json={"nombre": "Editada"}).status_code == 200
    assert client.patch(f"/api/sedes/{sid}/estado", headers=token_admin, json={"activa": False}).status_code == 200
    assert [f.accion for f in filas()] == ["CREAR", "EDITAR", "EDITAR"]
    assert all(f.entidad == "sedes" and f.sede_id == sid for f in filas())


def test_parametro_antes_despues(client, token_admin):
    parametro = Parametro(clave="tiempo_prep_promedio_min", valor="15")
    db.session.add(parametro)
    db.session.commit()
    assert client.put(f"/api/admin/parametros/{parametro.id}", headers=token_admin, json={"valor": "20"}).status_code == 200
    fila = filas()[0]
    assert fila.entidad == "parametros" and fila.accion == "EDITAR"
    assert fila.datos_antes["valor"] == "15" and fila.datos_despues["valor"] == "20"


@pytest.mark.parametrize("ruta", ["pedidos", "takeaway"])
def test_solo_entrega_se_audita(client, token_cocina, token_recepcionista, pedido_pedidos, ruta):
    pedido = db.session.get(Pedido, pedido_pedidos.id)
    pedido.estado_pago = "CONFIRMADO"
    db.session.commit()
    for estado in ("EN_PREPARACION", "LISTO"):
        assert client.patch(f"/api/pedidos/{pedido.id}/estado", headers=token_cocina, json={"estado": estado}).status_code == 200
    assert filas() == []
    assert client.patch(f"/api/pedidos/{pedido.id}/estado", headers=token_cocina, json={"estado": "ENTREGADO"}).status_code == 403
    assert client.patch(f"/api/{ruta}/{pedido.id}/estado", headers=token_recepcionista, json={"estado": "ENTREGADO"}).status_code == 200
    fila = filas()[0]
    assert fila.accion == "CAMBIAR_ESTADO" and fila.entidad == "pedidos"
    assert fila.datos_antes["estado"] == "LISTO"
    assert fila.datos_despues["estado"] == "ENTREGADO"


@pytest.mark.parametrize("fixture,email,password,auditado", [
    ("usuario_admin", "admin@prueba.com", "Admin123!", True),
    ("usuario_recepcionista", "recep@prueba.com", "Recep123!", True),
    ("usuario_cocina", "cocina@prueba.com", "Cocina123!", False),
    ("usuario_cliente", "cliente@prueba.com", "Cliente123!", False),
])
def test_login_solo_admin_exitoso(client, request, fixture, email, password, auditado):
    request.getfixturevalue(fixture)
    assert client.post("/api/auth/login", json={"email": email, "password": "Incorrecta123!"}).status_code == 401
    assert filas() == []
    assert client.post("/api/auth/login", json={"email": email, "password": password}).status_code == 200
    assert len(filas()) == int(auditado)
    if auditado:
        assert filas()[0].accion == "LOGIN"
        assert filas()[0].datos_despues is None


def test_motor_excluye_cliente_cocina(app, usuario_cliente, usuario_cocina):
    for usuario in Usuario.query.all():
        auditoria_service.registrar_auditoria(usuario.id, usuario.sede_id, "CREAR", "productos", 1)
    assert filas() == []


def test_rbac(client, token_admin, token_recepcionista, token_cocina, token_cliente):
    assert client.get("/api/admin/auditoria").status_code == 401
    for token in (token_recepcionista, token_cocina, token_cliente):
        assert client.get("/api/admin/auditoria", headers=token).status_code == 403
    assert client.get("/api/admin/auditoria", headers=token_admin).status_code == 200


def test_filtros_fechas_inclusivas_y_paginacion(client, token_admin, usuario_recepcionista, sede_demo):
    admin = Usuario.query.filter_by(rol="SUPER_ADMIN").one()
    recep = Usuario.query.filter_by(rol="ADMIN_SEDE").one()
    db.session.add_all([
        Auditoria(usuario_id=admin.id, sede_id=sede_demo.id, accion="EDITAR", entidad="productos", created_at=datetime(2026, 9, 1)),
        Auditoria(usuario_id=admin.id, sede_id=sede_demo.id, accion="CREAR", entidad="productos", created_at=datetime(2026, 9, 1, 23, 59, 59)),
        Auditoria(usuario_id=recep.id, accion="LOGIN", entidad="usuarios", created_at=datetime(2026, 9, 2)),
    ])
    db.session.commit()
    url = "/api/admin/auditoria"
    filtros = {"usuario_id": admin.id, "sede_id": sede_demo.id, "entidad": "productos", "fecha_desde": "2026-09-01", "fecha_hasta": "2026-09-01", "per_page": 1}
    datos = client.get(url, headers=token_admin, query_string=filtros).json
    assert datos["total"] == 2 and datos["pages"] == 2 and len(datos["items"]) == 1
    assert datos["items"][0]["usuario"]["email"] == admin.email
    assert datos["items"][0]["sede"]["nombre"] == sede_demo.nombre
    siguiente = client.get(url, headers=token_admin, query_string={**filtros, "page": 2}).json
    assert siguiente["items"][0]["id"] != datos["items"][0]["id"]
    assert client.get(url, headers=token_admin, query_string={"usuario_id": recep.id}).json["total"] == 1
    assert client.get(url, headers=token_admin, query_string={"sede_id": 999}).json["total"] == 0
    assert client.get(url, headers=token_admin, query_string={"entidad": "sedes"}).json["total"] == 0
    assert client.get(url, headers=token_admin, query_string={"fecha_desde": "2026-09-02"}).json["total"] == 1


@pytest.mark.parametrize("query", ["page=0", "per_page=101", "usuario_id=abc", "sede_id=-1", "fecha_desde=no", "fecha_desde=2026-10-01&fecha_hasta=2026-09-01"])
def test_filtros_invalidos(client, token_admin, query):
    assert client.get("/api/admin/auditoria?" + query, headers=token_admin).status_code == 400


def test_no_hay_endpoints_de_escritura(client, token_admin, sede_demo):
    client.post("/api/categorias", headers=token_admin, json={"nombre": "Inmutable", "sede_id": sede_demo.id})
    identificador = filas()[0].id
    for ruta in ("/api/admin/auditoria", f"/api/admin/auditoria/{identificador}"):
        for metodo in ("post", "put", "patch", "delete"):
            assert getattr(client, metodo)(ruta, headers=token_admin, json={"accion": "LOGIN"}).status_code in (404, 405)
    assert filas()[0].accion == "CREAR"


def test_operacion_rechazada_no_se_audita(client, token_recepcionista, platillo_otra_sede):
    assert client.put(f"/api/platillos/{platillo_otra_sede.id}", headers=token_recepcionista, json={"precio": 40}).status_code == 404
    assert filas() == []


# ---------------------------------------------------------------- mejora de usabilidad: parámetros visibles, acción y sanitizado
def test_el_cambio_de_un_parametro_aparece_en_el_listado_de_auditoria_que_ve_la_pantalla(client, token_admin):
    parametro = Parametro(clave="costo_delivery_fijo", valor="5.00")
    db.session.add(parametro)
    db.session.commit()
    assert client.put(f"/api/admin/parametros/{parametro.id}", headers=token_admin, json={"valor": "6"}).status_code == 200
    datos = client.get("/api/admin/auditoria", headers=token_admin, query_string={"entidad": "parametros"}).json
    assert datos["total"] == 1
    fila = datos["items"][0]
    assert (fila["accion"], fila["entidad"], fila["entidad_id"]) == ("EDITAR", "parametros", parametro.id)
    assert fila["datos_antes"] == {"id": parametro.id, "clave": "costo_delivery_fijo", "valor": "5.00", "sede_id": None}
    assert fila["datos_despues"]["valor"] == "6.00"


def test_filtro_por_accion(client, token_admin, sede_demo):
    admin = Usuario.query.filter_by(rol="SUPER_ADMIN").one()
    db.session.add_all([
        Auditoria(usuario_id=admin.id, accion="EDITAR", entidad="sedes"),
        Auditoria(usuario_id=admin.id, accion="CREAR", entidad="sedes"),
        Auditoria(usuario_id=admin.id, accion="EXPORTAR", entidad="reportes"),
    ])
    db.session.commit()
    url = "/api/admin/auditoria"
    assert client.get(url, headers=token_admin, query_string={"accion": "CREAR"}).json["total"] == 1
    assert client.get(url, headers=token_admin, query_string={"accion": "EXPORTAR", "entidad": "reportes"}).json["total"] == 1
    assert client.get(url, headers=token_admin, query_string={"accion": "EXPORTAR", "entidad": "sedes"}).json["total"] == 0
    assert client.get(url, headers=token_admin, query_string={"accion": "BORRAR_TODO"}).status_code == 400


def test_el_sanitizado_no_guarda_contrasenas_hashes_ni_tokens():
    from app.core.domain.auditoria import CAMPOS, filtrar_datos

    sensibles = ("password", "hash", "token", "secret", "secreto", "credencial", "contrasena", "contraseña", "api_key")
    for entidad, campos in CAMPOS.items():
        assert not [c for c in campos if any(s in c.lower() for s in sensibles)], entidad
    datos = {"id": 1, "nombre": "Ana", "email": "a@b.pe", "password": "x", "password_hash": "$2b$", "token": "t", "refresh_token": "r", "rol": "MOZO"}
    limpio = filtrar_datos("usuarios", datos)
    assert limpio == {"id": 1, "nombre": "Ana", "email": "a@b.pe", "rol": "MOZO"}
