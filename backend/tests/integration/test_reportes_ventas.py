"""Endpoint HU-49: matriz de roles, alcance y cabeceras."""
from datetime import timedelta
from decimal import Decimal
from io import BytesIO

from openpyxl import load_workbook

from app.core.domain.tiempo import ahora_columna
from app.models.auditoria import Auditoria
from app.models.detalle_pedido import DetallePedido
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.extensions import socketio


def _venta(session, sede_id, producto_id, *, monto="30.00", metodo="TARJETA", nombre="Producto reporte"):
    ahora = ahora_columna().replace(microsecond=0)
    pedido = Pedido(
        codigo=Pedido.generar_codigo(), sede_id=sede_id, invitado_nombre="Reporte", invitado_telefono="987000000",
        modalidad="RECOJO", estado="EN_PREPARACION", estado_pago="CONFIRMADO", subtotal=Decimal(monto),
        descuento=0, costo_delivery=0, total=Decimal(monto), estado_cambiado_at=ahora, created_at=ahora,
    )
    session.add(pedido)
    session.flush()
    session.add(DetallePedido(pedido_id=pedido.id, producto_id=producto_id, nombre_producto=nombre, cantidad=1, precio_unitario=Decimal(monto)))
    session.add(Pago(pedido_id=pedido.id, metodo=metodo, monto=Decimal(monto), estado="CONFIRMADO", confirmado_at=ahora))
    session.commit()


def _url_hoy():
    hoy = ahora_columna().date().isoformat()
    return f"/api/admin/reportes/ventas?desde={hoy}&hasta={hoy}"


def test_ventas_responde_d1_sin_cache_y_solo_dinero_texto(
    client, session, sede_demo, platillo_visible, token_recepcionista
):
    _venta(session, sede_demo.id, platillo_visible.id)
    respuesta = client.get(_url_hoy(), headers=token_recepcionista)
    cuerpo = respuesta.get_json()
    assert respuesta.status_code == 200 and respuesta.headers["Cache-Control"] == "no-store"
    assert cuerpo["resumen"]["ventas_netas"] == "30.00"
    assert cuerpo["resumen"]["cantidad_ventas"] == 1
    assert "por_sede" not in cuerpo


def test_matriz_de_roles_y_aislamiento_de_sede(
    client, session, sede_demo, sede_otra, platillo_visible, platillo_otra_sede,
    token_admin, token_recepcionista, token_cocina, token_cliente, token_mozo,
):
    _venta(session, sede_demo.id, platillo_visible.id, monto="30.00")
    _venta(session, sede_otra.id, platillo_otra_sede.id, monto="70.00", metodo="YAPE")
    url = _url_hoy()
    assert client.get(url).status_code == 401
    for token in (token_cocina, token_cliente, token_mozo):
        assert client.get(url, headers=token).status_code == 403

    propia = client.get(url, headers=token_recepcionista).get_json()
    assert propia["resumen"]["ventas_netas"] == "30.00"
    ajena = client.get(f"{url}&sede_id={sede_otra.id}", headers=token_recepcionista)
    assert ajena.status_code == 404 and ajena.get_json()["codigo"] == "RECURSO_NO_ENCONTRADO"

    global_ = client.get(url, headers=token_admin).get_json()
    assert global_["resumen"]["ventas_netas"] == "100.00"
    assert {fila["sede_id"] for fila in global_["por_sede"]} == {sede_demo.id, sede_otra.id}
    assert global_["por_producto"] == [
        {"producto_id": None, "nombre": "Producto reporte", "unidades": 2, "subtotal": "100.00", "porcentaje": 100.0}
    ]


def test_validacion_de_rango_del_endpoint(client, token_admin):
    for query, codigo in (
        ("desde=2026-11-02&hasta=2026-11-01", "RANGO_INVERTIDO"),
        ("desde=2025-01-01&hasta=2026-01-02", "RANGO_MAXIMO_EXCEDIDO"),
        ("desde=01-11-2026&hasta=2026-11-02", "FECHA_INVALIDA"),
    ):
        respuesta = client.get(f"/api/admin/reportes/ventas?{query}", headers=token_admin)
        assert respuesta.status_code == 422 and respuesta.get_json()["codigo"] == codigo


def test_exportaciones_d1_escapan_formulas_y_auditan_solo_metadatos(
    client, session, sede_demo, platillo_visible, token_admin
):
    _venta(session, sede_demo.id, platillo_visible.id, nombre="=No ejecutar")
    hoy = ahora_columna().date().isoformat()
    ruta = f"/api/admin/reportes/ventas/exportar?desde={hoy}&hasta={hoy}"

    excel = client.get(ruta + "&formato=xlsx", headers=token_admin)
    assert excel.status_code == 200
    assert excel.mimetype == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert ".xlsx" in excel.headers["Content-Disposition"]
    libro = load_workbook(BytesIO(excel.data), data_only=False)
    assert "'=No ejecutar" in [c.value for hoja in libro.worksheets for fila in hoja.iter_rows() for c in fila]

    pdf = client.get(ruta + "&formato=pdf", headers=token_admin)
    assert pdf.status_code == 200 and pdf.mimetype == "application/pdf"
    assert b"Reporte de ventas" in pdf.data

    auditorias = Auditoria.query.filter_by(accion="EXPORTAR", entidad="reportes").order_by(Auditoria.id).all()
    assert [fila.datos_despues for fila in auditorias] == [
        {"sede_id": None, "fecha_desde": hoy, "fecha_hasta": hoy, "formato": "XLSX", "modo": "CONSOLIDADO"},
        {"sede_id": None, "fecha_desde": hoy, "fecha_hasta": hoy, "formato": "PDF", "modo": "CONSOLIDADO"},
    ]
    assert all("monto" not in str(fila.datos_despues).lower() and "producto" not in str(fila.datos_despues).lower() for fila in auditorias)


def test_exportacion_valida_formato_y_respeta_alcance_de_sede(
    client, session, sede_demo, sede_otra, platillo_visible, platillo_otra_sede, token_recepcionista
):
    _venta(session, sede_demo.id, platillo_visible.id)
    _venta(session, sede_otra.id, platillo_otra_sede.id)
    hoy = ahora_columna().date().isoformat()
    ruta = f"/api/admin/reportes/ventas/exportar?desde={hoy}&hasta={hoy}"
    assert client.get(ruta + "&formato=csv", headers=token_recepcionista).get_json()["codigo"] == "FORMATO_EXPORTACION_INVALIDO"
    ajena = client.get(ruta + f"&formato=pdf&sede_id={sede_otra.id}", headers=token_recepcionista)
    assert ajena.status_code == 404 and ajena.get_json()["codigo"] == "RECURSO_NO_ENCONTRADO"


def test_exportacion_larga_usa_rq_fake_es_privada_y_avisa_por_socket(
    app, client, session, sede_demo, sede_otra, platillo_visible, token_admin, token_recepcionista
):
    _venta(session, sede_demo.id, platillo_visible.id)
    hoy = ahora_columna().date()
    datos = {"desde": (hoy - timedelta(days=31)).isoformat(), "hasta": hoy.isoformat(), "formato": "xlsx"}
    propio = socketio.test_client(app, auth={"token": token_admin["Authorization"].split(" ", 1)[1]})
    ajeno = socketio.test_client(app, auth={"token": token_recepcionista["Authorization"].split(" ", 1)[1]})
    assert propio.emit("unirse_reportes_personales", {}, callback=True) == {"ok": True}
    assert ajeno.emit("unirse_reportes_personales", {}, callback=True) == {"ok": True}
    propio.get_received(), ajeno.get_received()

    creada = client.post("/api/admin/reportes/ventas/exportar/solicitudes", json=datos, headers=token_admin)
    assert creada.status_code == 202 and creada.get_json()["estado"] == "PENDIENTE"
    solicitud_id = creada.get_json()["id"]
    estado = client.get(f"/api/admin/reportes/ventas/exportar/solicitudes/{solicitud_id}", headers=token_admin)
    assert estado.status_code == 200 and estado.get_json()["estado"] == "LISTO"
    descarga = client.get(f"/api/admin/reportes/ventas/exportar/solicitudes/{solicitud_id}/descargar", headers=token_admin)
    assert descarga.status_code == 200 and descarga.mimetype.endswith("spreadsheetml.sheet")
    for ruta in ("", "/descargar"):
        ajena_respuesta = client.get(
            f"/api/admin/reportes/ventas/exportar/solicitudes/{solicitud_id}{ruta}", headers=token_recepcionista
        )
        assert ajena_respuesta.status_code == 404 and ajena_respuesta.get_json()["codigo"] == "REPORTE_EXPIRADO"
    assert any(evento["name"] == "reporte_exportacion_actualizado" for evento in propio.get_received())
    assert ajeno.get_received() == []
    auditoria = Auditoria.query.filter_by(accion="EXPORTAR", entidad="reportes").one()
    assert set(auditoria.datos_despues) == {"sede_id", "fecha_desde", "fecha_hasta", "formato", "modo"}
    assert all(palabra not in str(auditoria.datos_despues).lower() for palabra in ("monto", "fila", "producto"))

    ajena_sede = client.post(
        "/api/admin/reportes/ventas/exportar/solicitudes",
        json={**datos, "sede_id": sede_otra.id}, headers=token_recepcionista,
    )
    assert ajena_sede.status_code == 404 and ajena_sede.get_json()["codigo"] == "RECURSO_NO_ENCONTRADO"


def test_exportacion_larga_distingue_cola_y_rango_inmediato(client, monkeypatch, token_admin):
    hoy = ahora_columna().date()
    datos = {"desde": (hoy - timedelta(days=31)).isoformat(), "hasta": hoy.isoformat(), "formato": "pdf"}
    directa = client.get("/api/admin/reportes/ventas/exportar", query_string=datos, headers=token_admin)
    assert directa.status_code == 422 and directa.get_json()["codigo"] == "RANGO_REQUIERE_COLA"

    from app.modules.reportes.application.exportaciones_async import ErrorColaNoDisponible
    from app.modules.reportes.presentation import routes

    class ColaCaida:
        def solicitar(self, **_kwargs):
            raise ErrorColaNoDisponible()

    monkeypatch.setattr(routes, "crear_servicio_exportaciones_asincronas", lambda: ColaCaida())
    respuesta = client.post("/api/admin/reportes/ventas/exportar/solicitudes", json=datos, headers=token_admin)
    assert respuesta.status_code == 503 and respuesta.get_json()["codigo"] == "COLA_NO_DISPONIBLE"


def test_nuevas_secciones_solo_con_alcance_global_y_sumando_las_ventas_netas(
    client, session, sede_demo, sede_otra, platillo_visible, platillo_otra_sede, token_admin, token_recepcionista,
):
    _venta(session, sede_demo.id, platillo_visible.id, monto="30.00")
    _venta(session, sede_otra.id, platillo_otra_sede.id, monto="70.00", metodo="YAPE")
    url = _url_hoy()
    global_ = client.get(url, headers=token_admin).get_json()
    por_sede = {f["sede_id"]: f for f in global_["por_sede"]}
    assert por_sede[sede_demo.id]["porcentaje"] == 30.0 and por_sede[sede_otra.id]["ticket_promedio"] == "70.00"
    for clave in ("por_hora", "por_modalidad", "por_metodo"):
        assert sum(Decimal(f["monto"]) for f in global_[clave]) == Decimal("100.00")
    assert {f["modalidad"]: f["porcentaje"] for f in global_["por_modalidad"]}["RECOJO"] == 100.0
    assert global_["comparacion"]["ventas_netas"]["anterior"] == "0.00"
    assert global_["comparacion"]["ventas_netas"]["variacion_pct"] is None

    propia = client.get(url, headers=token_recepcionista).get_json()  # Admin de Sede: solo su sede, sin comparativo
    assert "por_sede" not in propia and propia["resumen"]["ventas_netas"] == "30.00"
    assert sum(Decimal(f["monto"]) for f in propia["por_hora"]) == Decimal("30.00")
    una_sede = client.get(f"{url}&sede_id={sede_otra.id}", headers=token_admin).get_json()
    assert una_sede["resumen"]["ventas_netas"] == "70.00"


def test_orden_de_productos_y_validacion(client, session, sede_demo, platillo_visible, token_admin):
    _venta(session, sede_demo.id, platillo_visible.id)
    for orden in ("monto", "unidades"):
        assert client.get(f"{_url_hoy()}&orden={orden}", headers=token_admin).status_code == 200
    malo = client.get(f"{_url_hoy()}&orden=color", headers=token_admin)
    assert malo.status_code == 422 and malo.get_json()["codigo"] == "ORDEN_INVALIDO"


def test_la_exportacion_respeta_la_sede_y_trae_las_secciones_nuevas(
    client, session, sede_demo, sede_otra, platillo_visible, platillo_otra_sede, token_admin, token_recepcionista,
):
    _venta(session, sede_demo.id, platillo_visible.id, monto="30.00")
    _venta(session, sede_otra.id, platillo_otra_sede.id, monto="70.00")
    hoy = ahora_columna().date().isoformat()
    base = f"/api/admin/reportes/ventas/exportar?desde={hoy}&hasta={hoy}&formato=xlsx"
    for url, token, esperado in (
        (base, token_recepcionista, 30), (f"{base}&sede_id={sede_otra.id}", token_admin, 70), (base, token_admin, 100),
    ):
        respuesta = client.get(url, headers=token)
        assert respuesta.status_code == 200
        libro = load_workbook(BytesIO(respuesta.data))
        assert {"Por hora", "Por modalidad", "Por día", "Productos"} <= set(libro.sheetnames)
        etiqueta = next(c for fila in libro["Resumen"].iter_rows() for c in fila if c.value == "Ventas netas")
        assert libro["Resumen"].cell(etiqueta.row + 1, etiqueta.column).value == esperado
        assert ("Por sede" in libro.sheetnames) == (token is token_admin and url == base)
