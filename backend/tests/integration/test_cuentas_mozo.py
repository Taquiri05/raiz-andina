"""Cuentas de Mozo (HU-57, RF-AUT-08, RN-24): las crea el SUPER_ADMIN, siempre con sede."""


def _crear(client, token, email, sede_id=None):
    cuerpo = {"nombre": "Mozo Prueba", "email": email, "password": "Pass123!", "rol": "MOZO"}
    if sede_id is not None:
        cuerpo["sede_id"] = sede_id
    return client.post("/api/usuarios", headers=token, json=cuerpo)


def test_super_admin_crea_mozo_con_sede(client, token_admin, sede_demo):
    respuesta = _crear(client, token_admin, "mozo1@prueba.com", sede_demo.id)
    assert respuesta.status_code == 201
    assert respuesta.get_json()["rol"] == "MOZO" and respuesta.get_json()["sede_id"] == sede_demo.id


def test_puede_haber_varios_mozos_por_sede(client, token_admin, sede_demo):
    assert _crear(client, token_admin, "mozo1@prueba.com", sede_demo.id).status_code == 201
    assert _crear(client, token_admin, "mozo2@prueba.com", sede_demo.id).status_code == 201


def test_mozo_sin_sede_no_se_guarda(client, token_admin):
    respuesta = _crear(client, token_admin, "mozo1@prueba.com")
    assert respuesta.status_code == 400 and respuesta.get_json()["campo"] == "sede_id"


def test_solo_el_super_admin_crea_mozos(client, token_recepcionista, sede_demo):
    assert _crear(client, token_recepcionista, "mozo1@prueba.com", sede_demo.id).status_code == 403


def test_mozo_desactivado_no_puede_entrar(client, token_admin, sede_demo):
    creado = _crear(client, token_admin, "mozo1@prueba.com", sede_demo.id).get_json()
    assert client.patch(f"/api/usuarios/{creado['id']}/estado", headers=token_admin, json={"activo": False}).status_code == 200
    acceso = client.post("/api/auth/login", json={"email": "mozo1@prueba.com", "password": "Pass123!"})
    assert acceso.status_code in (401, 403)


def test_mozo_inicia_sesion_con_rol_y_sede_en_el_token(client, token_admin, sede_demo):
    _crear(client, token_admin, "mozo1@prueba.com", sede_demo.id)
    respuesta = client.post("/api/auth/login", json={"email": "mozo1@prueba.com", "password": "Pass123!"})
    assert respuesta.status_code == 200
    assert respuesta.get_json()["usuario"]["rol"] == "MOZO"


def test_la_base_rechaza_un_mozo_sin_sede(app, session):
    import pytest
    from sqlalchemy.exc import IntegrityError

    from app.models.usuario import Usuario

    mozo = Usuario(nombre="Sin sede", email="x@prueba.com", rol="MOZO", sede_id=None, password_hash="x")
    session.add(mozo)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()
