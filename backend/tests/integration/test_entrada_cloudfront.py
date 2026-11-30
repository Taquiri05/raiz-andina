"""Entrada definitiva: CloudFront (que sobrescribe CF-Connecting-IP) -> ALB interno -> web, sin red."""
FRONTEND = "https://raiz-andina.com"
ALB = "10.42.20.15"
REDES = ("10.42.20.0/24", "10.42.21.0/24")


def _entrar(client, ip, remoto=ALB):
    return client.post("/api/auth/login", json={"email": "nadie@example.com", "password": "incorrecta"},
                       headers={"CF-Connecting-IP": ip}, environ_overrides={"REMOTE_ADDR": remoto}).status_code


def test_cada_visitante_tras_el_alb_tiene_su_propio_limite_de_login(app, client):
    app.config["TRUSTED_PROXY_CIDRS"] = REDES
    assert [_entrar(client, "198.51.100.1") for _ in range(6)][-1] == 429
    assert _entrar(client, "198.51.100.2") != 429


def test_fuera_de_las_subredes_del_alb_la_cabecera_no_cambia_la_ip(app, client):
    app.config["TRUSTED_PROXY_CIDRS"] = REDES
    estados = [_entrar(client, f"198.51.100.{n}", remoto="10.42.10.7") for n in range(6)]
    assert estados[-1] == 429


def _sondeo(monkeypatch, origen):
    from app import create_app
    from config import TestingConfig

    monkeypatch.setattr(TestingConfig, "CORS_ORIGINS", FRONTEND)
    cliente = create_app("testing").test_client()
    return cliente.get("/socket.io/?EIO=4&transport=polling", headers={"Origin": origen})


def test_socketio_admite_el_dominio_del_frontend(monkeypatch):
    respuesta = _sondeo(monkeypatch, FRONTEND)
    assert respuesta.status_code == 200
    assert respuesta.headers["Access-Control-Allow-Origin"] == FRONTEND


def test_ambos_origenes_aprobados_se_admiten_en_api_y_socketio(monkeypatch):
    from app import create_app
    from config import TestingConfig

    contingencia = "https://raiz-andina-33q.pages.dev"
    monkeypatch.setattr(TestingConfig, "CORS_ORIGINS", f"{FRONTEND},{contingencia}")
    cliente = create_app("testing").test_client()
    for origen in (FRONTEND, contingencia):
        previa = cliente.options("/api/auth/login", headers={
            "Origin": origen, "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type"})
        sondeo = cliente.get("/socket.io/?EIO=4&transport=polling", headers={"Origin": origen})
        assert previa.headers["Access-Control-Allow-Origin"] == origen
        assert sondeo.status_code == 200 and sondeo.headers["Access-Control-Allow-Origin"] == origen


def test_socketio_rechaza_otro_origen(monkeypatch):
    respuesta = _sondeo(monkeypatch, "https://otro.example.com")
    assert respuesta.status_code == 400
    assert "Access-Control-Allow-Origin" not in respuesta.headers
