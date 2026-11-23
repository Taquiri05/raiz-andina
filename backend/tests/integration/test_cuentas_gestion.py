"""Gestión de cuentas del Súper Admin: edición, cambio de sede, restablecer contraseña y protecciones."""
import time
from datetime import time as hora

import pytest

from app.models.auditoria import Auditoria
from app.models.cuenta import Cuenta
from app.models.mesa import Mesa
from app.models.sede import Sede
from app.models.usuario import Usuario


def _crear(client, token, email, rol, sede_id, **extra):
    cuerpo = {"nombre": f"Cuenta {rol}", "email": email, "password": "Pass123!", "rol": rol, "sede_id": sede_id, **extra}
    respuesta = client.post("/api/usuarios", headers=token, json=cuerpo)
    assert respuesta.status_code == 201, respuesta.get_json()
    return respuesta.get_json()["id"]


def _id_de(app, email):
    with app.app_context():
        return Usuario.query.filter_by(email=email).one().id


def _sede_inactiva(app, session):
    with app.app_context():
        sede = Sede(nombre="Sede Cerrada", direccion="Jr. Cerrado 1", hora_apertura=hora(11, 0), hora_cierre=hora(22, 0), activa=False)
        session.add(sede)
        session.commit()
        return sede.id


def _auditoria(app, accion="EDITAR", entidad_id=None):
    with app.app_context():
        consulta = Auditoria.query.filter_by(entidad="usuarios", accion=accion)
        if entidad_id is not None:
            consulta = consulta.filter_by(entidad_id=entidad_id)
        return [(f.datos_antes, f.datos_despues) for f in consulta.order_by(Auditoria.id).all()]


# ---------------------------------------------------------------- listado
def test_el_listado_trae_ultimo_acceso_fecha_de_creacion_y_telefono(client, token_admin, sede_demo):
    uid = _crear(client, token_admin, "mozo.lista@prueba.com", "MOZO", sede_demo.id, telefono="987654321")
    antes = next(u for u in client.get("/api/usuarios", headers=token_admin).get_json() if u["id"] == uid)
    assert antes["telefono"] == "987654321" and antes["created_at"] and antes["ultimo_acceso"] is None
    assert client.post("/api/auth/login", json={"email": "mozo.lista@prueba.com", "password": "Pass123!"}).status_code == 200
    despues = next(u for u in client.get("/api/usuarios", headers=token_admin).get_json() if u["id"] == uid)
    assert despues["ultimo_acceso"]
    assert "password" not in str(despues)


# ---------------------------------------------------------------- editar
def test_editar_nombre_correo_y_telefono_con_auditoria(app, client, token_admin, sede_demo):
    uid = _crear(client, token_admin, "mozo.edita@prueba.com", "MOZO", sede_demo.id)
    respuesta = client.put(f"/api/usuarios/{uid}", headers=token_admin, json={
        "nombre": "Mozo Editado", "email": "mozo.nuevo@prueba.com", "telefono": "912345678",
    })
    assert respuesta.status_code == 200
    cuerpo = respuesta.get_json()
    assert (cuerpo["nombre"], cuerpo["email"], cuerpo["rol"]) == ("Mozo Editado", "mozo.nuevo@prueba.com", "MOZO")
    antes, despues = _auditoria(app, entidad_id=uid)[-1]
    assert antes["email"] == "mozo.edita@prueba.com" and despues["email"] == "mozo.nuevo@prueba.com"
    assert despues["telefono"] == "912345678"


def test_editar_con_un_correo_ya_usado_se_rechaza(client, token_admin, sede_demo):
    _crear(client, token_admin, "primero@prueba.com", "MOZO", sede_demo.id)
    segundo = _crear(client, token_admin, "segundo@prueba.com", "MOZO", sede_demo.id)
    respuesta = client.put(f"/api/usuarios/{segundo}", headers=token_admin, json={"email": "primero@prueba.com"})
    assert respuesta.status_code == 409 and respuesta.get_json()["campo"] == "email"
    # Su propio correo (aun cambiando mayúsculas) no cuenta como duplicado.
    assert client.put(f"/api/usuarios/{segundo}", headers=token_admin, json={"email": "SEGUNDO@prueba.com"}).status_code == 200


def test_editar_valida_correo_y_telefono_peruano(client, token_admin, sede_demo):
    uid = _crear(client, token_admin, "valida@prueba.com", "MOZO", sede_demo.id)
    assert client.put(f"/api/usuarios/{uid}", headers=token_admin, json={"email": "no-es-correo"}).status_code == 400
    assert client.put(f"/api/usuarios/{uid}", headers=token_admin, json={"telefono": "12345"}).status_code == 400


def test_editar_no_permite_cambiar_el_rol(client, token_admin, sede_demo):
    uid = _crear(client, token_admin, "rol@prueba.com", "MOZO", sede_demo.id)
    respuesta = client.put(f"/api/usuarios/{uid}", headers=token_admin, json={"rol": "ADMIN_SEDE"})
    assert respuesta.status_code == 400 and respuesta.get_json()["codigo"] == "ROL_INMUTABLE"
    # Enviar el mismo rol no cambia nada y es válido.
    assert client.put(f"/api/usuarios/{uid}", headers=token_admin, json={"rol": "MOZO", "nombre": "Sigue Mozo"}).status_code == 200


# ---------------------------------------------------------------- cambiar sede
def test_cambiar_a_una_sede_inactiva_se_rechaza(app, client, token_admin, session, sede_demo):
    uid = _crear(client, token_admin, "mozo.sede@prueba.com", "MOZO", sede_demo.id)
    inactiva = _sede_inactiva(app, session)
    respuesta = client.post(f"/api/usuarios/{uid}/sede", headers=token_admin, json={"sede_id": inactiva})
    assert respuesta.status_code == 409 and respuesta.get_json()["codigo"] == "SEDE_INACTIVA"
    with app.app_context():
        assert Usuario.query.get(uid).sede_id == sede_demo.id


def test_cambiar_a_una_sede_activa_cierra_las_sesiones_y_audita(app, client, token_admin, sede_demo, sede_otra):
    uid = _crear(client, token_admin, "mozo.mueve@prueba.com", "MOZO", sede_demo.id)
    sesion = client.post("/api/auth/login", json={"email": "mozo.mueve@prueba.com", "password": "Pass123!"}).get_json()
    cabecera = {"Authorization": f"Bearer {sesion['access_token']}"}
    assert client.get("/api/usuarios", headers=cabecera).status_code == 403          # token válido (pero no es Súper Admin)

    respuesta = client.post(f"/api/usuarios/{uid}/sede", headers=token_admin, json={"sede_id": sede_otra.id})
    assert respuesta.status_code == 200
    assert respuesta.get_json()["sede_id"] == sede_otra.id and respuesta.get_json()["sesiones_cerradas"] is True

    assert client.get("/api/usuarios", headers=cabecera).status_code == 401           # access revocado
    refresco = client.post("/api/auth/refresh", headers={"Authorization": f"Bearer {sesion['refresh_token']}"})
    assert refresco.status_code == 401                                                # refresh revocado
    time.sleep(1.1)                                                                   # los tokens nuevos son más recientes que la marca
    nuevo = client.post("/api/auth/login", json={"email": "mozo.mueve@prueba.com", "password": "Pass123!"})
    assert nuevo.status_code == 200 and nuevo.get_json()["usuario"]["sede_id"] == sede_otra.id
    antes, despues = _auditoria(app, entidad_id=uid)[-1]
    assert antes["sede_id"] == sede_demo.id and despues["sede_id"] == sede_otra.id and despues["sesiones_cerradas"] is True


def test_un_mozo_con_cuentas_de_mesa_abiertas_no_se_puede_mover(app, client, token_admin, token_mozo, mesa_familiar, sede_demo, sede_otra):
    abierta = client.post("/api/cuentas", headers=token_mozo, json={"mesa_id": mesa_familiar.id})
    assert abierta.status_code == 201
    uid = _id_de(app, "mozo1@prueba.com")
    respuesta = client.post(f"/api/usuarios/{uid}/sede", headers=token_admin, json={"sede_id": sede_otra.id})
    cuerpo = respuesta.get_json()
    assert respuesta.status_code == 409 and cuerpo["codigo"] == "TRABAJO_EN_CURSO"
    assert cuerpo["detalle"] == {"cuentas_abiertas": 1} and "cuenta" in cuerpo["error"]
    with app.app_context():
        assert Usuario.query.get(uid).sede_id == sede_demo.id
        assert Cuenta.query.filter_by(mozo_id=uid, estado="ABIERTA").count() == 1


def test_mover_a_la_misma_sede_o_a_una_inexistente_se_rechaza(client, token_admin, sede_demo):
    uid = _crear(client, token_admin, "mozo.igual@prueba.com", "MOZO", sede_demo.id)
    assert client.post(f"/api/usuarios/{uid}/sede", headers=token_admin, json={"sede_id": sede_demo.id}).status_code == 400
    assert client.post(f"/api/usuarios/{uid}/sede", headers=token_admin, json={"sede_id": 99999}).status_code == 400
    assert client.post(f"/api/usuarios/{uid}/sede", headers=token_admin, json={}).status_code == 400


# ---------------------------------------------------------------- protecciones
def test_el_super_admin_no_puede_desactivarse_a_si_mismo(app, client, token_admin, usuario_admin):
    uid = _id_de(app, "admin@prueba.com")
    respuesta = client.patch(f"/api/usuarios/{uid}/estado", headers=token_admin, json={"activo": False})
    assert respuesta.status_code == 409 and respuesta.get_json()["codigo"] == "AUTODESACTIVACION"
    with app.app_context():
        assert Usuario.query.get(uid).activo is True


def test_dejar_una_sede_sin_administrador_exige_confirmacion(app, client, token_admin, usuario_recepcionista, sede_demo):
    uid = _id_de(app, "recep@prueba.com")
    sin = client.patch(f"/api/usuarios/{uid}/estado", headers=token_admin, json={"activo": False})
    assert sin.status_code == 409 and sin.get_json()["codigo"] == "SEDE_SIN_ADMIN"
    assert sin.get_json()["detalle"]["requiere_confirmacion"] is True
    with app.app_context():
        assert Usuario.query.get(uid).activo is True
    con = client.patch(f"/api/usuarios/{uid}/estado", headers=token_admin, json={"activo": False, "confirmar_sin_admin": True})
    assert con.status_code == 200
    with app.app_context():
        assert Usuario.query.get(uid).activo is False


def test_con_otro_administrador_activo_no_hace_falta_confirmar(app, client, token_admin, usuario_recepcionista, sede_demo):
    _crear(client, token_admin, "segundo.admin@prueba.com", "ADMIN_SEDE", sede_demo.id)
    uid = _id_de(app, "recep@prueba.com")
    assert client.patch(f"/api/usuarios/{uid}/estado", headers=token_admin, json={"activo": False}).status_code == 200


def test_mover_al_ultimo_administrador_tambien_exige_confirmacion(app, client, token_admin, usuario_recepcionista, sede_demo, sede_otra):
    uid = _id_de(app, "recep@prueba.com")
    sin = client.post(f"/api/usuarios/{uid}/sede", headers=token_admin, json={"sede_id": sede_otra.id})
    assert sin.status_code == 409 and sin.get_json()["codigo"] == "SEDE_SIN_ADMIN"
    con = client.post(f"/api/usuarios/{uid}/sede", headers=token_admin, json={"sede_id": sede_otra.id, "confirmar_sin_admin": True})
    assert con.status_code == 200 and con.get_json()["sede_id"] == sede_otra.id


def test_desactivar_cierra_las_sesiones_de_la_cuenta(client, token_admin, sede_demo):
    uid = _crear(client, token_admin, "mozo.baja@prueba.com", "MOZO", sede_demo.id)
    sesion = client.post("/api/auth/login", json={"email": "mozo.baja@prueba.com", "password": "Pass123!"}).get_json()
    assert client.patch(f"/api/usuarios/{uid}/estado", headers=token_admin, json={"activo": False}).status_code == 200
    assert client.get("/api/usuarios", headers={"Authorization": f"Bearer {sesion['access_token']}"}).status_code == 401


# ---------------------------------------------------------------- restablecer contraseña
def test_restablecer_sin_correo_configurado_explica_y_audita_sin_contrasena(app, client, token_admin, sede_demo):
    uid = _crear(client, token_admin, "mozo.reset@prueba.com", "MOZO", sede_demo.id)
    respuesta = client.post(f"/api/usuarios/{uid}/restablecer-password", headers=token_admin)
    cuerpo = respuesta.get_json()
    assert respuesta.status_code == 200 and cuerpo["enviado"] is False
    assert "todavía no está configurado" in cuerpo["mensaje"] and set(cuerpo) == {"enviado", "mensaje"}
    assert "Pass123!" not in respuesta.get_data(as_text=True)
    assert _auditoria(app, entidad_id=uid)[-1][1]["restablecimiento"] == "correo_no_configurado"
    # La contraseña sigue siendo la de siempre.
    assert client.post("/api/auth/login", json={"email": "mozo.reset@prueba.com", "password": "Pass123!"}).status_code == 200


def test_restablecer_con_correo_envia_el_enlace_del_flujo_de_recuperacion(app, client, token_admin, sede_demo, monkeypatch):
    from app.modules.autenticacion import bootstrap

    enviados = []

    class CorreoCaptura:
        def enviar(self, destinatario, asunto, cuerpo):
            enviados.append((destinatario, asunto, cuerpo))

    monkeypatch.setattr(bootstrap, "correo_configurado", lambda: True)
    monkeypatch.setattr(bootstrap, "crear_correo", lambda: CorreoCaptura())
    uid = _crear(client, token_admin, "mozo.enlace@prueba.com", "MOZO", sede_demo.id)
    respuesta = client.post(f"/api/usuarios/{uid}/restablecer-password", headers=token_admin)
    cuerpo = respuesta.get_json()
    assert respuesta.status_code == 200 and cuerpo["enviado"] is True and "mozo.enlace@prueba.com" in cuerpo["mensaje"]
    assert len(enviados) == 1 and enviados[0][0] == "mozo.enlace@prueba.com"
    enlace = enviados[0][2]
    assert "/restablecer-contrasena?token=" in enlace
    token = enlace.split("token=")[1].split()[0]
    assert token not in respuesta.get_data(as_text=True) and "Pass123!" not in respuesta.get_data(as_text=True)
    assert _auditoria(app, entidad_id=uid)[-1][1]["restablecimiento"] == "enlace_enviado"
    # El enlace es el de siempre: sirve para elegir la nueva contraseña.
    nuevo = client.post("/api/auth/restablecer", json={"token": token, "nueva_contraseña": "Nueva-Clave-123"})
    assert nuevo.status_code in (200, 204)


def test_restablecer_una_cuenta_inactiva_se_rechaza(client, token_admin, sede_demo):
    uid = _crear(client, token_admin, "mozo.off@prueba.com", "MOZO", sede_demo.id)
    client.patch(f"/api/usuarios/{uid}/estado", headers=token_admin, json={"activo": False})
    respuesta = client.post(f"/api/usuarios/{uid}/restablecer-password", headers=token_admin)
    assert respuesta.status_code == 409 and respuesta.get_json()["codigo"] == "CUENTA_INACTIVA"


# ---------------------------------------------------------------- permisos
@pytest.mark.parametrize("metodo, ruta, cuerpo", [
    ("put", "/api/usuarios/{id}", {"nombre": "Otro nombre"}),
    ("post", "/api/usuarios/{id}/sede", {"sede_id": 1}),
    ("post", "/api/usuarios/{id}/restablecer-password", None),
    ("patch", "/api/usuarios/{id}/estado", {"activo": False}),
])
def test_solo_el_super_admin_gestiona_cuentas(client, token_admin, token_recepcionista, token_cocina, token_mozo, token_cliente, sede_demo, metodo, ruta, cuerpo):
    uid = _crear(client, token_admin, "objetivo@prueba.com", "MOZO", sede_demo.id)
    for token in (token_recepcionista, token_cocina, token_mozo, token_cliente):
        respuesta = getattr(client, metodo)(ruta.format(id=uid), headers=token, json=cuerpo)
        assert respuesta.status_code == 403, (metodo, ruta)
    assert getattr(client, metodo)(ruta.format(id=uid), json=cuerpo).status_code == 401


@pytest.mark.parametrize("metodo, ruta, cuerpo", [
    ("put", "/api/usuarios/99999", {"nombre": "Nadie"}),
    ("post", "/api/usuarios/99999/sede", {"sede_id": 1}),
    ("post", "/api/usuarios/99999/restablecer-password", None),
    ("patch", "/api/usuarios/99999/estado", {"activo": False}),
])
def test_una_cuenta_inexistente_devuelve_404(client, token_admin, metodo, ruta, cuerpo):
    assert getattr(client, metodo)(ruta, headers=token_admin, json=cuerpo).status_code == 404
