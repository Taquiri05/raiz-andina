import json
from types import SimpleNamespace

import pytest
import requests
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import RedisError, TimeoutError as RedisTimeoutError

from app.modules.chatbot.application.ports import LimiteProveedor, ProveedorNoDisponible
from app.modules.chatbot.infrastructure.groq import GroqInterprete


def test_desactivado_por_defecto(app, client):
    app.config["CHATBOT_ENABLED"] = False
    assert client.get("/api/chatbot/estado").json == {"habilitado": False}
    assert client.post("/api/chatbot/conversacion", json={"mensaje": "Hola"}).status_code == 404


class Modelo:
    def redactar(self, hechos):
        return None

    def __init__(self, accion="consultar_sedes", error=None):
        self.accion = accion
        self.error = error

    def decidir(self, mensaje, contexto):
        if self.error:
            raise self.error()
        return self.accion, {}


@pytest.fixture
def chatbot(app):
    app.config["CHATBOT_ENABLED"] = True
    app.extensions["chatbot_interprete"] = Modelo()
    return app


def test_catalogo_real_de_fixture_en_la_sede(app, client, chatbot, sede_demo, platillo_visible):
    app.extensions["chatbot_interprete"] = Modelo("buscar_platos")
    consulta = {"mensaje": "Ver platos", "sede_id": sede_demo.id}
    respuesta = client.post("/api/chatbot/conversacion", json=consulta)
    assert respuesta.status_code == 200
    assert respuesta.json["productos"][0]["nombre"] == platillo_visible.nombre
    assert len(respuesta.json["conversacion"]) == 43
    otra = client.post("/api/chatbot/conversacion", json={**consulta, "sede_id": 99, "mensaje": "otra sede"})
    assert otra.status_code == 200 and otra.json["productos"] == []


def test_estado_y_cuota_repeticion(client, chatbot, sede_demo):
    assert client.get("/api/chatbot/estado").json == {"habilitado": True}
    datos = {"mensaje": "¿Dónde están?", "sede_id": sede_demo.id}
    resp = client.post("/api/chatbot/conversacion", json=datos)
    assert resp.status_code == 200 and sede_demo.nombre in resp.json["mensaje"]
    assert client.post("/api/chatbot/conversacion", json=datos).status_code == 200
    assert client.post("/api/chatbot/conversacion", json={
        **datos, "conversacion": resp.json["conversacion"],
    }).status_code == 429


@pytest.mark.parametrize(("error", "estado"), [(LimiteProveedor, 429), (ProveedorNoDisponible, 503)])
def test_fallo_no_afecta_el_sistema_principal(app, client, chatbot, error, estado):
    app.extensions["chatbot_interprete"] = Modelo(error=error)
    assert client.post("/api/chatbot/conversacion", json={"mensaje": "Quiero saber los horarios"}).status_code == estado
    assert client.get("/api/health").status_code == 200


def test_validacion(client, chatbot):
    assert client.post("/api/chatbot/conversacion", json={"mensaje":"x"*481}).status_code == 400
    assert client.post("/api/chatbot/conversacion", json={"mensaje":"x","sede_id":True}).status_code == 400
    assert client.post("/api/chatbot/conversacion", json={"mensaje":"x","conversacion":"externa"}).status_code == 400


def test_adapter_maneja_429_sin_red(monkeypatch):
    class Respuesta:
        status_code = 429
    monkeypatch.setattr("app.modules.chatbot.infrastructure.groq.requests.post", lambda *a, **k: Respuesta())
    with pytest.raises(LimiteProveedor):
        GroqInterprete("clave-ficticia", "openai/gpt-oss-20b", 5, 256).decidir("hola", {})


def _evento_503(caplog, respuesta):
    assert respuesta.status_code == 503
    assert respuesta.json == {
        "error": "El asistente no está disponible en este momento. Puedes seguir usando la carta y las reservas.",
        "codigo": "CHATBOT_NO_DISPONIBLE",
    }
    registro, = [
        r for r in caplog.records if r.name == "app.modules.chatbot.presentation.routes"
    ]
    mensaje = registro.getMessage()
    evento = json.loads(mensaje)
    assert evento["evento"] == "chatbot.fallo_503"
    assert evento["request_id"] == respuesta.headers["X-Request-ID"]
    assert registro.exc_info is None
    for valor in ("clave-ficticia", "sensible", "token-ficticio", "texto-reservado"):
        assert valor not in mensaje
    return evento


@pytest.mark.parametrize("estado,cuerpo,error,categoria,codigo,motivo", [
    (400, {"error": {"code": "tool_use_failed", "failed_generation": "sensible"}},
     None, "groq_herramienta_invalida", "tool_use_failed", None),
    (401, {"error": {"code": "invalid_api_key", "message": "clave-ficticia"}},
     None, "groq_http", "invalid_api_key", None),
    (502, {"error": {"code": "sensible"}}, None, "groq_http", None, None),
    (200, {"choices": [{"finish_reason": "length", "message": {"content": "sensible"}}]},
     None, "groq_herramienta_invalida", None, "length"),
    (200, {"choices": [{"finish_reason": "tool_calls", "message": {
        "tool_calls": [{"function": {"name": "consultar_sedes", "arguments": "sensible"}}],
    }}]}, None, "groq_herramienta_invalida", None, "tool_calls"),
    (200, {"sensible": "respuesta inválida"}, None, "groq_respuesta_invalida", None, None),
    (None, None, requests.ReadTimeout("sensible"), "groq_timeout", None, None),
    (None, None, requests.ConnectionError("sensible"), "groq_transporte", None, None),
])
def test_registro_503_groq(app, client, caplog, monkeypatch, estado, cuerpo, error, categoria, codigo, motivo):
    app.config.update(CHATBOT_ENABLED=True, GROQ_API_KEY="clave-ficticia")

    def simular(*args, **kwargs):
        if error:
            raise error
        return type("Respuesta", (), {"status_code": estado, "json": lambda self: cuerpo})()

    monkeypatch.setattr("app.modules.chatbot.infrastructure.groq.requests.post", simular)
    respuesta = client.post("/api/chatbot/conversacion", json={"mensaje": "texto-reservado"},
                            headers={"Authorization": "Bearer token-ficticio", "X-Request-ID": "sensible"})
    evento = _evento_503(caplog, respuesta)
    assert evento == {
        "evento": "chatbot.fallo_503", "request_id": respuesta.headers["X-Request-ID"],
        "componente": "groq", "categoria": categoria, "estado_http": estado,
        "codigo_proveedor": codigo, "motivo_finalizacion": motivo,
    }


@pytest.mark.parametrize("operacion,error,categoria", [
    ("cuota", RedisError, "redis_error"),
    ("leer_contexto", RedisConnectionError, "redis_conexion"),
    ("guardar_contexto", RedisTimeoutError, "redis_timeout"),
])
def test_registro_503_redis(client, chatbot, caplog, monkeypatch, operacion, error, categoria):
    redis = chatbot.extensions["redis"]

    def fallar(*args, **kwargs):
        raise error("sensible")

    if operacion == "leer_contexto":
        monkeypatch.setattr(redis, "get", fallar)
    else:
        pipeline_original = redis.pipeline

        def pipeline_controlado(*args, **kwargs):
            pipe = pipeline_original(*args, **kwargs)
            if operacion == "cuota":
                monkeypatch.setattr(pipe, "mget", fallar)
            else:
                set_original = pipe.set

                def set_controlado(clave, *args, **kwargs):
                    if clave.startswith("chatbot:contexto:"):
                        fallar()
                    return set_original(clave, *args, **kwargs)

                monkeypatch.setattr(pipe, "set", set_controlado)
            return pipe

        monkeypatch.setattr(redis, "pipeline", pipeline_controlado)
    respuesta = client.post("/api/chatbot/conversacion", json={
        "mensaje": "texto-reservado", "conversacion": "A" * 43,
    })
    evento = _evento_503(caplog, respuesta)
    assert evento["componente"] == "redis"
    assert evento["categoria"] == categoria
    assert evento["operacion"] == operacion


def test_navegadores_invitados_reciben_respuestas_y_contextos_independientes(chatbot):
    a = chatbot.test_client(use_cookies=False)
    b = chatbot.test_client(use_cookies=False)
    ruta = "/api/chatbot/conversacion"
    primero = a.post(ruta, json={"mensaje": "¿Dónde queda el restaurante?"})
    segundo = b.post(ruta, json={"mensaje": "¿Cuáles son los horarios?"})
    assert primero.status_code == segundo.status_code == 200
    assert primero.json["conversacion"] != segundo.json["conversacion"]
    assert primero.headers["X-Request-ID"] != segundo.headers["X-Request-ID"]


def test_adaptador_redacta_con_resultado_de_herramienta_sin_ejecutar_otra(app, client, monkeypatch):
    app.config.update(CHATBOT_ENABLED=True, GROQ_API_KEY="clave-ficticia")
    llamadas = []

    def simular(url, *, headers, json, timeout, allow_redirects):
        llamadas.append((json, timeout))
        if len(llamadas) == 1:
            opcion = {"finish_reason": "tool_calls", "message": {"tool_calls": [
                {"id": "call_pagos", "type": "function", "function": {"name": "consultar_pagos", "arguments": "{}"}},
            ]}}
        else:
            info = json["messages"][-1]["content"]
            assert "tarjeta" in info and json["messages"][-1]["role"] == "tool"
            assert json["messages"][-1]["tool_call_id"] == "call_pagos"
            assert json["tool_choice"] == "auto" and sum(timeout) <= sum(llamadas[0][1])
            opcion = {"finish_reason": "stop", "message": {"content": "Con gusto. [[hechos]]"}}
        return type("Respuesta", (), {"status_code": 200, "json": lambda self: {"choices": [opcion]}})()

    monkeypatch.setattr("app.modules.chatbot.infrastructure.groq.requests.post", simular)
    resultado = client.post("/api/chatbot/conversacion", json={"mensaje": "se puede pagar con llape?"})
    assert resultado.status_code == 200
    assert resultado.json["mensaje"].startswith("Con gusto.")
    assert "Yape" in resultado.json["mensaje"]
    assert len(llamadas) == 2 and llamadas[0][0]["tool_choice"] == "auto"


def test_respuesta_directa_hace_una_llamada_y_sigue_disponible_para_invitados(app, client, monkeypatch):
    app.config.update(CHATBOT_ENABLED=True, GROQ_API_KEY="clave-ficticia")
    llamadas = []

    def simular(url, **opciones):
        llamadas.append(opciones["json"])
        opcion = {"finish_reason": "stop", "message": {"content": "¡Hasta pronto!"}}
        return type("Respuesta", (), {"status_code": 200, "json": lambda self: {"choices": [opcion]}})()

    monkeypatch.setattr("app.modules.chatbot.infrastructure.groq.requests.post", simular)
    resultado = client.post("/api/chatbot/conversacion", json={"mensaje": "chau"})
    assert resultado.status_code == 200 and resultado.json["mensaje"] == "¡Hasta pronto!"
    assert len(llamadas) == 1


def test_cuota_de_proveedor_preserva_el_resultado_verificado(app, client, monkeypatch):
    app.config.update(CHATBOT_ENABLED=True, GROQ_API_KEY="clave-ficticia", CHATBOT_RPM_GLOBAL=1)
    llamadas = []

    def simular(url, **opciones):
        llamadas.append(opciones["json"])
        opcion = {"finish_reason": "tool_calls", "message": {"tool_calls": [
            {"id": "call_pagos", "type": "function", "function": {"name": "consultar_pagos", "arguments": "{}"}},
        ]}}
        return type("Respuesta", (), {"status_code": 200, "json": lambda self: {"choices": [opcion]}})()

    monkeypatch.setattr("app.modules.chatbot.infrastructure.groq.requests.post", simular)
    resultado = client.post("/api/chatbot/conversacion", json={"mensaje": "aceptan Yape?"})
    assert resultado.status_code == 200 and "Yape" in resultado.json["mensaje"]
    assert len(llamadas) == 1


def test_conversacion_generativa_cambia_de_tema_y_recupera_referencias(
    app, client, sede_demo, platillo_visible, monkeypatch,
):
    app.config.update(CHATBOT_ENABLED=True, GROQ_API_KEY="clave-ficticia", CHATBOT_RPM_ORIGEN=12)
    turnos = {
        "Puedo pagar con Yape": ("consultar_pagos", {}, "Por supuesto. En línea puedes pagar con Yape o tarjeta."),
        "A qué hora cierran": ("consultar_sedes", {}, "Te comparto el horario de esta sede."),
        f"tienen {platillo_visible.nombre}?": (
            "buscar_platos", {"consulta": platillo_visible.nombre}, "Te muestro el plato que encontré en la carta.",
        ),
        "y cuánto cuesta": ("buscar_platos", {}, "El precio que figura en la carta está en la tarjeta del plato."),
        "ta bien gracias": (None, {}, "¡Gracias a ti! Aquí estoy si necesitas algo más."),
        "sflshugy fjrg": (None, {}, "No conseguí entenderte. ¿Puedes escribir la consulta de nuevo?"),
    }
    intercambios = []

    def simular(url, **opciones):
        cuerpo = opciones["json"]
        mensajes = cuerpo["messages"]
        usuarios = [m for m in mensajes if m["role"] == "user"]
        actual = json.loads(usuarios[-1]["content"])["mensaje_actual"]
        herramienta, parametros, texto = turnos[actual]
        es_resultado = mensajes[-1]["role"] == "tool"
        intercambios.append((actual, es_resultado))
        if actual == "A qué hora cierran":
            assert len(usuarios) == 1 and "Yape" not in usuarios[0]["content"]
        if actual == "y cuánto cuesta":
            assert len(usuarios) == 1
            contexto = json.loads(usuarios[-1]["content"])["contexto_verificado"]
            assert contexto["consulta"] == platillo_visible.nombre
            assert "Yape" not in json.dumps(contexto)
        if herramienta and not es_resultado:
            opcion = {"finish_reason":"tool_calls","message":{"tool_calls":[{
                "id":"call_turno","type":"function","function":{
                    "name":herramienta,"arguments":json.dumps(parametros),
                },
            }]}}
        else:
            if es_resultado:
                assert mensajes[-1]["tool_call_id"] == "call_turno"
                hechos = json.loads(mensajes[-1]["content"])
                if herramienta == "buscar_platos":
                    assert hechos["platos"][0]["nombre"] == platillo_visible.nombre
                    assert float(hechos["platos"][0]["precio"]) == float(platillo_visible.precio)
                if herramienta == "consultar_sedes":
                    assert sede_demo.nombre in hechos["informacion"]
            opcion = {"finish_reason":"stop","message":{"content":"Con gusto. [[hechos]]" if herramienta else texto}}
        return type("Respuesta", (), {"status_code":200,"json":lambda self:{"choices":[opcion]}})()

    monkeypatch.setattr("app.modules.chatbot.infrastructure.groq.requests.post", simular)
    ahora = [0]
    monkeypatch.setattr("app.modules.chatbot.infrastructure.contexto.time", SimpleNamespace(time=lambda: ahora[0]))
    conversacion = None
    for indice, (pregunta, (herramienta, _, texto)) in enumerate(turnos.items()):
        ahora[0] = (indice // 3) * 60
        r = client.post("/api/chatbot/conversacion", json={
            "mensaje": pregunta, "conversacion": conversacion, "sede_id": sede_demo.id,
        })
        assert r.status_code == 200
        if herramienta:
            assert r.json["mensaje"].startswith("Con gusto.")
            if herramienta != "consultar_pagos":
                assert "Yape" not in r.json["mensaje"]
        else:
            assert r.json["mensaje"] == texto
        conversacion = r.json["conversacion"]
    assert len(intercambios) == 10
    contexto = json.loads(app.extensions["redis"].get("chatbot:contexto:" + conversacion))["contexto"]
    assert "historial" not in contexto
    assert contexto["consulta"] == platillo_visible.nombre


def test_proxy_identifica_origen_solamente_si_es_confiable(chatbot):
    chatbot.config.update(TRUSTED_PROXY_CIDRS=("192.0.2.10/32",), CHATBOT_RPM_ORIGEN=1)
    ruta = "/api/chatbot/conversacion"
    with chatbot.test_client() as client:
        def consulta(remoto, ip, num):
            return client.post(ruta, json={"mensaje":f"Consulta {num} sobre horarios"},
                               headers={"CF-Connecting-IP":ip}, environ_overrides={"REMOTE_ADDR":remoto})
        for n in range(2):
            assert consulta("192.0.2.10", f"198.51.100.{n + 1}", n).status_code == 200
        for n in range(2):
            assert consulta("192.0.2.11", f"198.51.100.{n + 1}", n + 2).status_code == 200
        assert consulta("192.0.2.11", "198.51.100.44", 5).status_code == 429


def test_chatbot_reparte_cuota_por_ip_y_conserva_turnos_completos(client, app, monkeypatch):
    app.config.update(CHATBOT_ENABLED=True, GROQ_API_KEY="clave-ficticia",
                      CHATBOT_RPM_GLOBAL=12, CHATBOT_RPD_GLOBAL=300, CHATBOT_RPM_ORIGEN=5)
    monkeypatch.setattr("app.modules.chatbot.infrastructure.contexto.time", SimpleNamespace(time=lambda: 0))
    usos = []

    def simular(*args, **kwargs):
        mensajes = kwargs["json"]["messages"]
        if mensajes[-1]["role"] == "tool":
            opcion = {"finish_reason": "stop", "message": {"content": "Claro. [[hechos]]"}}
        else:
            opcion = {"finish_reason": "tool_calls", "message": {"tool_calls": [{
                "id": "consulta-simulada", "type": "function",
                "function": {"name": "consultar_pagos", "arguments": "{}"},
            }]}}
        usos.append(mensajes[-1]["role"])
        return SimpleNamespace(status_code=200, json=lambda: {"choices": [opcion]})

    monkeypatch.setattr("app.modules.chatbot.infrastructure.groq.requests.post", simular)

    def consultar(ip, mensaje, conversacion=None):
        return client.post("/api/chatbot/conversacion", environ_overrides={"REMOTE_ADDR": ip},
                           json={"mensaje": mensaje, "conversacion": conversacion})

    ip_a, ip_b = "198.18.0.1", "198.18.0.2"
    conversacion = None
    for mensaje in ("¿Aceptan Yape?", "¿Puedo usar tarjeta?", "¿Cómo se paga en línea?"):
        respuesta = consultar(ip_a, mensaje, conversacion)
        assert respuesta.status_code == 200 and "Yape" in respuesta.json["mensaje"]
        assert conversacion is None or respuesta.json["conversacion"] == conversacion
        conversacion = respuesta.json["conversacion"]

    bloqueada = consultar(ip_a, "¿Qué formas de pago tienen?", conversacion)
    assert bloqueada.status_code == 429 and bloqueada.json["codigo"] == "CHATBOT_LIMITE"
    assert usos == ["user", "tool"] * 3

    visitante = consultar(ip_b, "¿Se puede pagar con Yape?")
    assert visitante.status_code == 200 and "Yape" in visitante.json["mensaje"]
    assert visitante.json["conversacion"] != conversacion
    assert usos == ["user", "tool"] * 4
