from datetime import time, timedelta
import json
from types import SimpleNamespace

from app.core.domain.tiempo import hoy_lima
from app.modules.chatbot.application.ports import FuentePublicaNoDisponible
from app.modules.chatbot.infrastructure.catalogo import CatalogoDesdeServicios
from app.modules.menu.bootstrap import crear_servicio_menu
from app.modules.sedes.bootstrap import crear_servicio_sedes


class ModeloSimulado:
    accion = "consultar_carta"
    datos = {}
    texto = None

    def decidir(self, mensaje, contexto):
        return self.accion, self.datos

    def redactar(self, hechos):
        return self.texto


def activar(app, modelo):
    app.config.update(CHATBOT_ENABLED=True, CHATBOT_RPM_ORIGEN=12,
                      CHATBOT_RPM_GLOBAL=25, GROQ_API_KEY="solo-pruebas")
    app.extensions["chatbot_interprete"] = modelo


def llamar(client, texto, sede_id=None):
    r = client.post("/api/chatbot/conversacion", json={"mensaje": texto, "sede_id": sede_id})
    assert r.status_code == 200, r.json
    return r.json


def test_carta_y_chatbot_comparten_categorias_y_cambios(app, client, sede_demo):
    modelo = ModeloSimulado()
    activar(app, modelo)
    sede_id = sede_demo.id
    ruta = f"/api/categorias?sede_id={sede_id}"
    inicial = client.get(ruta).json
    assert all(c["nombre"] != "Infusiones naturales" for c in inicial)
    with app.app_context():
        servicio = crear_servicio_menu()
        categoria = servicio.crear_categoria({"sede_id": sede_id, "nombre": "Infusiones naturales"})
        foto = "https://res.cloudinary.com/demo/actual.jpg"
        producto = servicio.crear_platillo({
            "categoria_id": categoria["id"], "nombre": "Agua de hierbas",
            "precio": 8, "descripcion": "Preparación con muña", "imagen_url": foto,
        }, sede_id)
    canon = client.get(ruta).json
    publicados = {p["id"]: p for c in canon for p in c["platillos"]}
    modelo.accion, modelo.datos = "buscar_platos", {"consulta": "infusiones naturales"}
    modelo.texto = "No tenemos infusiones naturales."
    tarjeta, = llamar(client, "¿Tienen infusiones?", sede_id)["productos"]
    assert tarjeta["id"] in publicados
    assert float(tarjeta["precio"]) == publicados[tarjeta["id"]]["precio"]
    assert tarjeta["imagen"] == foto
    assert "No tenemos" not in llamar(client, "¿Hay infusiones naturales?", sede_id)["mensaje"]
    with app.app_context():
        servicio = crear_servicio_menu()
        servicio.actualizar_platillo(producto["id"], {
            "precio": 11, "descripcion": "Ahora con toronjil",
            "imagen_url": "https://res.cloudinary.com/demo/nueva.jpg",
        }, sede_id)
        servicio.marcar_agotado_manual(producto["id"], True, sede_id)
    nueva, = llamar(client, "¿Qué infusiones aparecen en la carta?", sede_id)["productos"]
    assert float(nueva["precio"]) == 11
    assert nueva["descripcion"] == "Ahora con toronjil"
    assert nueva["imagen"].endswith("/nueva.jpg")
    assert nueva["disponible"] is False
    with app.app_context():
        crear_servicio_menu().cambiar_visibilidad_platillo(producto["id"], False, sede_id)
    assert llamar(client, "¿Publican infusiones?", sede_id)["productos"] == []
    assert producto["id"] not in [p["id"] for c in client.get(ruta).json for p in c["platillos"]]


def test_sede_nueva_y_actualizada_se_resuelve_por_direccion(app, client, sede_demo):
    modelo = ModeloSimulado()
    activar(app, modelo)
    with app.app_context():
        sedes = crear_servicio_sedes()
        oficina = sedes.crear_sede({"nombre":"Sede Feria", "direccion":"Jr. Los Sauces 52",
                                  "hora_apertura": time(8), "hora_cierre":time(15)})
    modelo.accion, modelo.datos = "consultar_sedes", {"sede":"Jr Los Sauces"}
    resultado = llamar(client, "¿Abren temprano en Jr. Los Sauces?", sede_demo.id)
    assert "Sede Feria" in resultado["mensaje"] and "8:00 a. m." in resultado["mensaje"]
    with app.app_context():
        crear_servicio_sedes().actualizar_sede(oficina["id"], {
            "direccion":"Av. Los Jardines 61", "hora_apertura":time(10),
        })
    modelo.datos = {"sede":"Av Los Jardines"}
    info = llamar(client, "¿Qué horario tiene Av. Los Jardines?", sede_demo.id)["mensaje"]
    assert "Av. Los Jardines 61" in info and "10:00 a. m." in info


def test_reserva_utiliza_la_disponibilidad_publica(app, client, sede_demo, mesa_familiar):
    modelo = ModeloSimulado()
    activar(app, modelo)
    parametros = {"fecha":(hoy_lima()+timedelta(days=2)).isoformat(),"hora":"14:00",
                  "tipo_ocasion":"familiar","num_personas":4}
    resultado = client.get("/api/reservas/disponibilidad", query_string={**parametros, "sede_id": sede_demo.id})
    assert resultado.status_code == 200 and resultado.json["disponible"]
    modelo.accion, modelo.datos = "disponibilidad_reserva", parametros
    chat = llamar(client, "¿Hay mesa familiar para cuatro en esa fecha?", sede_demo.id)
    assert "Se encontró disponibilidad" in chat["mensaje"]


def test_dos_fuentes_en_un_turno(app, client, sede_demo, platillo_visible, monkeypatch):
    app.config.update(CHATBOT_ENABLED=True, GROQ_API_KEY="solo-pruebas")
    llamadas = []

    def simular(url, **opciones):
        cuerpo = opciones["json"]
        llamadas.append(cuerpo)
        paso = len(llamadas)
        if paso <= 2:
            nombre = "consultar_sedes" if paso == 1 else "buscar_platos"
            datos = {} if paso == 1 else {"consulta":platillo_visible.nombre}
            opcion = {"finish_reason":"tool_calls","message":{"tool_calls":[{
                "id":f"call_{paso}","type":"function","function":{"name":nombre,"arguments":json.dumps(datos)},
            }]}}
        else:
            assert cuerpo["tool_choice"] == "none"
            resultados = [json.loads(m["content"]) for m in cuerpo["messages"] if m["role"]=="tool"]
            assert sede_demo.nombre in resultados[0]["informacion"]
            assert resultados[1]["platos"][0]["nombre"] == platillo_visible.nombre
            opcion = {"finish_reason":"stop","message":{"content":"Con gusto. [[hechos]]"}}
        return type("Respuesta", (), {"status_code":200,"json":lambda self:{"choices":[opcion]}})()

    monkeypatch.setattr("app.modules.chatbot.infrastructure.groq.requests.post", simular)
    resultado = llamar(client, "¿Cuál es el horario y qué plato tienen?", sede_demo.id)
    assert resultado["mensaje"].startswith("Con gusto.")
    assert sede_demo.nombre in resultado["mensaje"]
    assert resultado["productos"][0]["id"] == platillo_visible.id
    assert len(llamadas) == 3


def test_fallo_fuente_publica_no_se_reporta_como_catalogo_vacio(app, client, caplog):
    class Caido(CatalogoDesdeServicios):
        def sedes(self):
            raise FuentePublicaNoDisponible("sedes")
    modelo = ModeloSimulado()
    modelo.accion = "consultar_sedes"
    activar(app, modelo)
    app.extensions["chatbot_catalogo"] = Caido()
    r = client.post("/api/chatbot/conversacion", json={"mensaje":"¿Qué sedes tienen?"})
    assert r.status_code == 503 and r.json["codigo"] == "CHATBOT_NO_DISPONIBLE"
    assert r.headers["X-Request-ID"] in caplog.text
    assert "servicio_publico" in caplog.text


def test_chatbot_sigue_distintivo_publico_al_cambiar_las_ventas(
    app, client, session, sede_demo, sede_otra, categoria_pollos, platillo_visible, platillo_otra_sede, monkeypatch,
):
    from tests.integration.test_mas_vendido_automatico import _venta

    sede = sede_demo.id
    otra = sede_otra.id
    fotografia = "https://res.cloudinary.com/demo/destacado.jpg"
    with app.app_context():
        segundo = crear_servicio_menu().crear_platillo({
            "categoria_id": categoria_pollos.id,
            "nombre": "Sopa de temporada", "precio": 19, "imagen_url": fotografia,
        }, sede)

    app.config.update(CHATBOT_ENABLED=True, GROQ_API_KEY="solo-pruebas")
    enviados = []

    def simular(url, **opciones):
        cuerpo = opciones["json"]
        enviados.append(cuerpo)
        ultimo = cuerpo["messages"][-1]
        if ultimo["role"] == "tool":
            hechos = json.loads(ultimo["content"])
            indicador = hechos["indicador_ventas"]
            assert set(indicador) == {"periodo_dias", "producto"}
            assert indicador["periodo_dias"] == 30
            assert all(k not in hechos for k in ("ventas", "unidades", "ingresos", "ranking"))
            texto = (f"{indicador['producto']} lleva el distintivo de los últimos 30 días."
                     if indicador["producto"] else "No hay distintivo para los últimos 30 días.")
            if indicador["producto"] == "Sopa de temporada":
                texto = "Sopa de temporada vendió 30 unidades en los últimos 30 días."
            opcion = {"finish_reason":"stop","message":{"content":texto}}
        else:
            assert any(t["function"]["name"] == "consultar_mas_vendido" for t in cuerpo["tools"])
            opcion = {"finish_reason":"tool_calls","message":{"tool_calls":[{
                "id":"call_popularidad","type":"function",
                "function":{"name":"consultar_mas_vendido","arguments":"{}"},
            }]}}
        return type("Respuesta", (), {"status_code":200,"json":lambda self:{"choices":[opcion]}})()

    monkeypatch.setattr("app.modules.chatbot.infrastructure.groq.requests.post", simular)

    def ganador_publico(sede_id):
        carta = client.get(f"/api/categorias?sede_id={sede_id}").json
        return [p for c in carta for p in c["platillos"] if "MAS_VENDIDO" in p["etiquetas"]]

    ahora = [0]
    monkeypatch.setattr("app.modules.chatbot.infrastructure.contexto.time", SimpleNamespace(time=lambda: ahora[0]))
    assert llamar(client, "qué es lo que más sale por aquí", sede)["productos"] == []
    _venta(session, sede, platillo_visible, 2)
    _venta(session, otra, platillo_otra_sede, 6)
    with app.app_context():
        menu = crear_servicio_menu()
        menu.invalidar_cache_carta_sede(sede)
        menu.invalidar_cache_carta_sede(otra)
    anterior = llamar(client, "qué plato se vendió más", sede)
    assert anterior["productos"][0]["id"] == ganador_publico(sede)[0]["id"] == platillo_visible.id
    assert llamar(client, "cuál es el popular", otra)["productos"][0]["id"] == platillo_otra_sede.id

    from app.models.producto import Producto
    _venta(session, sede, session.get(Producto, segundo["id"]), 8)
    with app.app_context():
        crear_servicio_menu().invalidar_cache_carta_sede(sede)
    ahora[0] = 60
    actual = llamar(client, "cuál piden más", sede)
    publico, = ganador_publico(sede)
    tarjeta, = actual["productos"]
    assert tarjeta["id"] == publico["id"] == segundo["id"]
    assert float(tarjeta["precio"]) == publico["precio"] == 19
    assert tarjeta["imagen"] == fotografia
    assert "30 días" in actual["mensaje"] and "unidades" not in actual["mensaje"]
    assert len(enviados) == 8


def test_recomendado_y_favoritos_son_indicadores_distintos(app, client, sede_demo):
    modelo = ModeloSimulado()
    activar(app, modelo)
    modelo.accion = "consultar_destacado"
    r = llamar(client, "qué recomiendan hoy", sede_demo.id)
    assert "recomendado" in r["mensaje"] and "30 días" not in r["mensaje"]
    modelo.accion, modelo.datos = "orientar", {"tema":"favoritos"}
    r = llamar(client, "cómo veo los platos que guardé como favoritos", sede_demo.id)
    assert "personales" in r["mensaje"] and r["productos"] == []


def test_groq_simulado_elige_categoria_y_backend_valida_las_opciones(app, client, sede_demo, platillo_visible, monkeypatch):
    app.config.update(CHATBOT_ENABLED=True, GROQ_API_KEY="ficticia")
    sede = sede_demo.id
    with app.app_context():
        categoria = crear_servicio_menu().crear_categoria({"sede_id":sede, "nombre":"Para brindar"})
        crear_servicio_menu().crear_platillo({
            "sede_id":sede, "categoria_id":categoria["id"], "nombre":"Infusión de la casa",
            "descripcion":"Bebida caliente", "precio":5, "activo":True,
        })
    envios = []

    def simular(*args, **kwargs):
        mensajes = kwargs["json"]["messages"]
        envios.append(mensajes[-1]["role"])
        if mensajes[-1]["role"] == "tool":
            hechos = json.loads(mensajes[-1]["content"])
            assert hechos["opciones_verificadas"][0]["total"] == "5.00"
            opcion = {"finish_reason":"stop","message":{"content":"Con gusto. [[hechos]]"}}
        else:
            herramienta = next(t for t in kwargs["json"]["tools"] if t["function"]["name"]=="recomendar_por_presupuesto")
            assert herramienta["function"]["parameters"]["properties"]["categorias"]["items"]["type"]=="string"
            llamada = {"id":"prueba-menu","function":{"name":"recomendar_por_presupuesto",
                        "arguments":json.dumps({"categorias":["Para brindar"],"presupuesto":20})}}
            opcion = {"finish_reason":"tool_calls","message":{"tool_calls":[llamada]}}
        return type("Respuesta", (), {"status_code":200,"json":lambda self:{"choices":[opcion]}})()

    monkeypatch.setattr("app.modules.chatbot.infrastructure.groq.requests.post", simular)
    respuesta = llamar(client, "Tengo 20 soles y quiero algo de Para brindar", sede)
    propuesta, = respuesta["alternativas"]
    assert propuesta["productos"][0]["nombre"] == "Infusión de la casa"
    assert propuesta["total"] == "5.00" and propuesta["restante"] == "15.00"
    assert envios == ["user","tool"]
