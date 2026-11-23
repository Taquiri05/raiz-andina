"""Kardex de inventario: valorización, saldos, resumen de movimientos y exportación a Excel."""
from datetime import timedelta
from decimal import Decimal
from io import BytesIO

import pytest
from openpyxl import load_workbook

from tests.disenio_excel import verificar_composicion

from app.core.domain.tiempo import ahora_columna, hoy_lima
from app.extensions import db
from app.models.auditoria import Auditoria
from app.models.insumo import Insumo
from app.models.movimiento_inventario import MovimientoInventario
from app.modules.inventario.domain import consumo_diario, dias_cobertura, reposicion_sugerida, valorizar

URL = "/api/inventario/kardex/excel"


def _mov(insumo_id, tipo, cantidad, resultante, dias_atras=0, costo=None, motivo=None, pedido_id=None):
    db.session.add(MovimientoInventario(
        insumo_id=insumo_id, tipo=tipo, cantidad=Decimal(str(cantidad)), stock_resultante=Decimal(str(resultante)),
        costo_unitario=None if costo is None else Decimal(str(costo)), motivo=motivo, pedido_id=pedido_id,
        created_at=ahora_columna() - timedelta(days=dias_atras, minutes=1),
    ))


def _insumo(sede_id, nombre="Pollo", unidad="KG", stock=0, minimo=0, activo=True):
    insumo = Insumo(sede_id=sede_id, nombre=nombre, unidad=unidad, stock_actual=Decimal(str(stock)), stock_minimo=Decimal(str(minimo)), activo=activo)
    db.session.add(insumo)
    db.session.flush()
    return insumo.id


def _libro(respuesta):
    assert respuesta.status_code == 200, respuesta.get_data(as_text=True)
    return load_workbook(BytesIO(respuesta.data))


def _fila(hoja, texto, columna=3):
    """Fila cuya columna `columna` (1 = primera de la tabla, es decir la B) vale `texto`; sin el espaciador de la A."""
    for fila in hoja.iter_rows():
        if fila[columna].value == texto:
            return fila[1:]
    raise AssertionError(f"No hay fila «{texto}»")


# Un relleno de alerta es rojo o ámbar suave; las filas normales llevan solo el blanco/crema alternado del estilo común.
ALERTAS = {"00FDE2C8", "00F8D0CB"}


def _fila_cabecera(hoja, texto):
    """Número de la fila de encabezado (tras el banner de la marca) cuya primera celda es `texto`."""
    return _fila(hoja, texto, 1)[0].row


def _periodo(dias):
    return {"desde": (hoy_lima() - timedelta(days=dias)).isoformat(), "hasta": hoy_lima().isoformat()}


# --- reglas puras --------------------------------------------------------------------------------------------
def test_promedio_ponderado_con_dos_entradas_a_precios_distintos():
    movs = [
        {"tipo": "ENTRADA", "cantidad": Decimal("10"), "stock_resultante": Decimal("10"), "costo_unitario": Decimal("2")},
        {"tipo": "ENTRADA", "cantidad": Decimal("10"), "stock_resultante": Decimal("20"), "costo_unitario": Decimal("4")},
        {"tipo": "SALIDA_VENTA", "cantidad": Decimal("-5"), "stock_resultante": Decimal("15"), "costo_unitario": None},
        {"tipo": "REVERSION", "cantidad": Decimal("5"), "stock_resultante": Decimal("20"), "costo_unitario": None},
        {"tipo": "ENTRADA", "cantidad": Decimal("20"), "stock_resultante": Decimal("40"), "costo_unitario": None},
    ]
    v = valorizar(movs)
    assert v[0]["costo_promedio"] == Decimal("2")
    assert v[1]["costo_promedio"] == Decimal("3.0000")            # (10×2 + 10×4) / 20
    assert (v[2]["costo_unitario"], v[2]["costo_total"]) == (Decimal("3.0000"), Decimal("-15.00"))
    assert v[3]["costo_total"] == Decimal("15.00")                  # la reversión devuelve al promedio vigente
    assert v[4]["costo_unitario"] == Decimal("3.0000") and v[4]["saldo_valorizado"] == Decimal("120.00")  # entrada sin costo: promedio vigente


def test_sin_costos_todo_queda_en_none():
    v = valorizar([{"tipo": "ENTRADA", "cantidad": Decimal("5"), "stock_resultante": Decimal("5"), "costo_unitario": None}])
    assert v[0] == {"costo_unitario": None, "costo_total": None, "costo_promedio": None, "saldo_valorizado": None}


def test_consumo_diario_cobertura_y_reposicion_sugerida():
    consumo = consumo_diario(Decimal("14"), 7)
    assert consumo == Decimal("2")
    assert dias_cobertura(Decimal("5"), consumo) == Decimal("2.5")
    assert dias_cobertura(Decimal("5"), Decimal("0")) is None
    assert reposicion_sugerida(consumo, Decimal("5")) == Decimal("9.000")     # 2 × 7 − 5
    assert reposicion_sugerida(consumo, Decimal("20")) == Decimal("0.000")    # nunca negativa


# --- saldos ----------------------------------------------------------------------------------------------------------
@pytest.fixture
def pollo(app, session, sede_demo):
    """Pollo con historia: entrada hace 10 días, venta hace 5, ajuste hace 2, reversión hoy. Stock actual = 12."""
    with app.app_context():
        insumo_id = _insumo(sede_demo.id, stock=12, minimo=3)
        _mov(insumo_id, "ENTRADA", 20, 20, 10, costo=2, motivo="Stock inicial")
        _mov(insumo_id, "SALIDA_VENTA", -6, 14, 5, motivo="Venta del pedido X")
        _mov(insumo_id, "AJUSTE", -4, 10, 2, motivo="Merma")
        _mov(insumo_id, "ENTRADA", 3, 13, 1, costo=4, motivo="Reposición")
        _mov(insumo_id, "SALIDA_VENTA", -2, 11, 1)
        _mov(insumo_id, "REVERSION", 1, 12, 0, motivo="Cancelación")
        db.session.commit()
        return insumo_id


def test_el_saldo_final_del_kardex_coincide_con_el_stock_actual(client, token_recepcionista, pollo):
    libro = _libro(client.get(URL, headers=token_recepcionista, query_string=_periodo(30)))

    kardex = libro["Kardex"]
    assert _fila(kardex, "Saldo inicial")[5].value == 0
    assert _fila(kardex, "Saldo final")[5].value == 12
    resumen = _fila(libro["Resumen"], "Pollo", 2)
    # Stock inicial 0, +20 +3 entradas, −8 salidas, −4 ajustes, +1 reversión = 12
    assert [c.value for c in resumen[3:9]] == [0, 23, 8, -4, 1, 12]


def test_el_saldo_inicial_es_correcto_cuando_el_periodo_empieza_en_el_pasado(client, token_recepcionista, pollo):
    libro = _libro(client.get(URL, headers=token_recepcionista, query_string=_periodo(3)))

    kardex = libro["Kardex"]
    assert _fila(kardex, "Saldo inicial")[5].value == 14       # tras la venta de hace 5 días, antes del ajuste de hace 2
    assert _fila(kardex, "Saldo final")[5].value == 12
    resumen = _fila(libro["Resumen"], "Pollo", 2)
    assert [c.value for c in resumen[3:9]] == [14, 3, 2, -4, 1, 12]


def test_valorizacion_y_columnas_de_valor_con_costos(client, token_recepcionista, pollo):
    libro = _libro(client.get(URL, headers=token_recepcionista, query_string=_periodo(30)))

    resumen = _fila(libro["Resumen"], "Pollo", 2)
    # Promedio: 20 @ 2.00, tras vender 6, ajustar -4 → 10 en stock; entra 3 @ 4.00 → (10×2 + 3×4)/13 = 2.4615 → 2.46
    assert round(resumen[13].value, 2) == 2.46
    assert round(resumen[14].value, 2) == round(12 * 2.4615, 2)
    total = _fila(libro["Resumen"], "Total", 1)   # «Total» en la primera columna (Categoría)
    assert total[14].value == resumen[14].value   # la suma en «Valor del stock»
    # Las demás celdas quedan vacías pero con el relleno de totales.
    assert all(c.value is None and c.fill.fgColor.rgb == "00EBDCC3" for c in total[1:14])
    assert total[0].fill.fgColor.rgb == "00EBDCC3" and total[14].fill.fgColor.rgb == "00EBDCC3"
    cabecera = _fila_cabecera(libro["Resumen"], "Categoría")
    assert libro["Resumen"].cell(cabecera, 2).value == "Categoría" and libro["Resumen"].cell(cabecera, 16).value == "Valor del stock"


def test_sin_costos_las_columnas_de_valor_muestran_raya_y_nada_falla(app, client, token_recepcionista, sede_demo):
    with app.app_context():
        insumo_id = _insumo(sede_demo.id, "Sal", stock=5)
        _mov(insumo_id, "ENTRADA", 5, 5, 2)
        db.session.commit()

    libro = _libro(client.get(URL, headers=token_recepcionista, query_string=_periodo(7)))

    resumen = _fila(libro["Resumen"], "Sal", 2)
    assert resumen[13].value == "—" and resumen[14].value == "—"
    assert _fila(libro["Kardex"], "Saldo final")[8].value == "—"
    assert _fila(libro["Resumen"], "Total", 1)[14].value == "—"


# --- consumo, cobertura y reposición en el libro ----------------------------------------------------------------------


def test_hoja_de_reposicion_solo_incluye_lo_que_la_necesita(app, client, token_recepcionista, sede_demo):
    with app.app_context():
        _insumo(sede_demo.id, "Abundante", stock=100, minimo=1)
        _insumo(sede_demo.id, "Agotado", stock=0, minimo=2)
        db.session.commit()

    libro = _libro(client.get(URL, headers=token_recepcionista, query_string=_periodo(7)))

    nombres = [f[2].value for f in libro["Reposición sugerida"].iter_rows(min_row=2)]
    assert "Agotado" in nombres and "Abundante" not in nombres
    assert _fila(libro["Resumen"], "Agotado", 2)[10].value == "Agotado"


# --- libro, nombre, seguridad y auditoría -----------------------------------------------------------------------------------
def test_trae_las_cuatro_hojas_el_nombre_y_registra_la_auditoria(app, client, token_recepcionista, pollo, sede_demo):
    periodo = _periodo(30)
    respuesta = client.get(URL, headers=token_recepcionista, query_string=periodo)

    libro = _libro(respuesta)
    assert libro.sheetnames == ["Resumen", "Kardex", "Movimientos", "Reposición sugerida"]
    assert respuesta.headers["Content-Disposition"] == f'attachment; filename="kardex-sede-central-{periodo["desde"]}-{periodo["hasta"]}.xlsx"'
    cab = _fila_cabecera(libro["Movimientos"], "Fecha")
    assert libro["Movimientos"].auto_filter.ref and libro["Movimientos"].freeze_panes == f"A{cab + 1}"
    assert libro["Movimientos"].max_row == cab + 6
    with app.app_context():
        auditoria = Auditoria.query.filter_by(accion="EXPORTAR", entidad="inventario").one()
        assert auditoria.datos_despues["fecha_desde"] == periodo["desde"] and auditoria.sede_id == sede_demo.id


def test_el_excel_del_kardex_usa_el_diseno_centrado_de_la_marca_y_conserva_su_contenido(client, token_recepcionista, pollo):
    libro = _libro(client.get(URL, headers=token_recepcionista, query_string=_periodo(30)))
    assert libro.sheetnames == ["Resumen", "Kardex", "Movimientos", "Reposición sugerida"]
    # (columnas de la tabla, columnas de texto largo): Resumen/Insumo, Kardex/Documento, Movimientos/Insumo y Motivo, Reposición/Insumo.
    reglas = {"Resumen": (15, (1,)), "Kardex": (9, (2,)), "Movimientos": (12, (1, 5)), "Reposición sugerida": (8, (1,))}
    for nombre, (columnas, largas) in reglas.items():
        hoja = libro[nombre]
        filas = verificar_composicion(hoja, columnas, largas=largas)
        assert hoja.sheet_properties.tabColor.rgb == "009C4A1E" and hoja.page_setup.orientation == "landscape"
        assert hoja.page_setup.fitToWidth == 1 and hoja.print_options.horizontalCentered
        assert any(str(c.value).startswith("Generado:") for f in hoja.iter_rows(max_row=8) for c in f if c.value)
        assert all(hoja.cell(filas["encabezado"][0], 2 + i).fill.fgColor.rgb == "002E1C12" for i in range(columnas))
    resumen = libro["Resumen"]
    cab = _fila_cabecera(resumen, "Categoría")
    total = _fila(resumen, "Total", 1)
    assert all(c.font.b and c.fill.fgColor.rgb == "00EBDCC3" for c in total[:15])
    # Filtros y paneles congelados apuntan a la tabla desplazada una columna (B) y bajo su encabezado.
    assert resumen.auto_filter.ref == f"B{cab}:P{total[0].row - 1}" and resumen.freeze_panes == f"A{cab + 1}"
    mov, rep = libro["Movimientos"], libro["Reposición sugerida"]
    cab_mov, cab_rep = _fila_cabecera(mov, "Fecha"), _fila_cabecera(rep, "Categoría")
    assert mov.auto_filter.ref == f"B{cab_mov}:M{mov.max_row}" and mov.freeze_panes == f"A{cab_mov + 1}"
    assert rep.auto_filter.ref.startswith(f"B{cab_rep}:I") and rep.freeze_panes == f"A{cab_rep + 1}"
    # Cada bloque por insumo del Kardex ocupa las mismas columnas: títulos combinados del mismo ancho.
    kardex = libro["Kardex"]
    bloques = [r for r in kardex.merged_cells.ranges if r.min_row > 7]
    assert bloques and all((r.min_col, r.max_col) == (2, 10) for r in bloques)
    # El contenido y los cálculos no cambian: el saldo final del kardex sigue siendo el stock actual.
    assert _fila(libro["Kardex"], "Saldo final")[5].value == _fila(resumen, "Pollo", 2)[8].value


def test_filtros_de_tipo_e_insumo_se_respetan_en_kardex_y_movimientos(client, token_recepcionista, pollo):
    libro = _libro(client.get(URL, headers=token_recepcionista, query_string={**_periodo(30), "tipo": "ENTRADA", "insumo_id": pollo}))

    assert libro["Movimientos"].max_row == _fila_cabecera(libro["Movimientos"], "Fecha") + 2
    assert _fila(libro["Kardex"], "Saldo final")[5].value == 12  # los saldos siguen siendo los reales


def test_rango_mayor_a_366_dias_o_sin_fechas_devuelve_400(client, token_recepcionista):
    assert client.get(URL, headers=token_recepcionista, query_string=_periodo(366)).status_code == 400
    assert client.get(URL, headers=token_recepcionista, query_string=_periodo(365)).status_code == 200
    assert client.get(URL, headers=token_recepcionista).status_code == 400
    assert client.get(URL, headers=token_recepcionista, query_string={"desde": "2026-02-01", "hasta": "2026-01-01"}).status_code == 400
    assert client.get(URL, headers=token_recepcionista, query_string={"desde": "ayer", "hasta": "hoy"}).status_code == 400


def test_exportar_el_insumo_de_otra_sede_devuelve_404_y_sin_sesion_401(client, token_admin_sede2, token_recepcionista, pollo, sede_otra):
    assert client.get(URL, headers=token_admin_sede2, query_string={**_periodo(7), "insumo_id": pollo}).status_code in (403, 404)
    libro = _libro(client.get(URL, headers=token_admin_sede2, query_string=_periodo(7)))
    assert _fila_o_nada(libro["Resumen"], "Pollo") is None   # nunca ve los insumos de otra sede
    assert client.get(URL, query_string=_periodo(7)).status_code == 401


def _fila_o_nada(hoja, texto):
    return next((f[1:] for f in hoja.iter_rows() if f[2].value == texto), None)


# --- movimientos: filtros, resumen y responsable ---------------------------------------------------------------------------
def test_movimientos_traen_responsable_pedido_y_valor_consumido(app, client, token_recepcionista, pollo, pedido_pedidos):
    with app.app_context():
        mov = MovimientoInventario.query.filter_by(insumo_id=pollo, tipo="REVERSION").one()
        mov.pedido_id = pedido_pedidos.id
        db.session.commit()
        codigo = pedido_pedidos.codigo

    lista = client.get("/api/inventario/movimientos", headers=token_recepcionista, query_string={"insumo_id": pollo, "por_pagina": 50}).get_json()
    assert all(i["responsable"] == "Sistema" and i["unidad"] == "KG" for i in lista["items"])
    por_codigo = client.get("/api/inventario/movimientos", headers=token_recepcionista, query_string={"codigo": codigo[-4:].lower()}).get_json()
    assert [i["pedido_codigo"] for i in por_codigo["items"]] == [codigo]

    resumen = client.get("/api/inventario/movimientos/resumen", headers=token_recepcionista, query_string={"insumo_id": pollo}).get_json()
    assert (resumen["entradas"], resumen["salidas_venta"], resumen["ajustes"], resumen["reversiones"]) == (2, 2, 1, 1)
    # Salidas (−6 −2) y reversión (+1) valorizadas al promedio vigente: −6×2 −2×2.4615 +1×2.4615 = −14.46 → consumo 14.46
    assert resumen["valor_consumido"] == pytest.approx(14.46, abs=0.01)


def test_resumen_sin_costos_no_informa_valor_consumido(app, client, token_recepcionista, sede_demo):
    with app.app_context():
        insumo_id = _insumo(sede_demo.id, "Sal", stock=3)
        _mov(insumo_id, "ENTRADA", 5, 5, 1)
        _mov(insumo_id, "SALIDA_VENTA", -2, 3, 0)
        db.session.commit()

    resumen = client.get("/api/inventario/movimientos/resumen", headers=token_recepcionista).get_json()
    assert resumen["valor_consumido"] is None and resumen["salidas_venta"] == 1


def test_el_costo_unitario_se_registra_en_reposicion_alta_y_lote(app, client, token_recepcionista, sede_demo):
    creado = client.post("/api/inventario/insumos", headers=token_recepcionista, json={"nombre": "Aceite", "unidad": "L", "stock_actual": "10", "stock_minimo": "1", "costo_unitario": "8.50"}).get_json()
    assert client.post(f"/api/inventario/insumos/{creado['id']}/reposiciones", headers=token_recepcionista, json={"cantidad": "10", "costo_unitario": "9.50"}).status_code == 201
    assert client.post("/api/inventario/insumos/lote", headers=token_recepcionista, json={"items": [{"nombre": "Sal", "unidad": "KG", "stock_actual": "2", "stock_minimo": "1", "costo_unitario": "1.20"}, {"nombre": "Pimienta", "unidad": "G", "stock_actual": "2", "stock_minimo": "1"}]}).status_code == 201
    malo = client.post(f"/api/inventario/insumos/{creado['id']}/reposiciones", headers=token_recepcionista, json={"cantidad": "1", "costo_unitario": "-1"})
    assert malo.status_code == 400

    with app.app_context():
        costos = {i.nombre: [m.costo_unitario for m in MovimientoInventario.query.filter_by(insumo_id=i.id).order_by(MovimientoInventario.id)] for i in Insumo.query.filter_by(sede_id=sede_demo.id)}
        assert costos["Aceite"] == [Decimal("8.5000"), Decimal("9.5000")]
        assert costos["Sal"] == [Decimal("1.2000")] and costos["Pimienta"] == [None]
    lista = client.get("/api/inventario/movimientos", headers=token_recepcionista, query_string={"insumo_id": creado["id"], "por_pagina": 10}).get_json()["items"]
    assert [i["costo_unitario"] for i in lista] == [9.5, 8.5] and lista[0]["saldo_valorizado"] == 180.0


# --- insumos desactivados -------------------------------------------------------------------------------------------------
@pytest.fixture
def con_desactivados(app, sede_demo):
    with app.app_context():
        _insumo(sede_demo.id, "Activo", stock=0, minimo=2)
        _insumo(sede_demo.id, "Viejo sin movimientos", stock=0, minimo=2, activo=False)
        con_mov = _insumo(sede_demo.id, "Viejo con movimientos", stock=1, minimo=5, activo=False)
        _mov(con_mov, "ENTRADA", 1, 1, 2)
        db.session.commit()


def _nombres(hoja):
    return [f[2].value for f in hoja.iter_rows(min_row=2) if f[2].value and f[2].value != "Insumo"]


def test_la_reposicion_sugerida_nunca_incluye_desactivados(client, token_recepcionista, con_desactivados):
    for extra in ({}, {"incluir_desactivados": "true"}):
        libro = _libro(client.get(URL, headers=token_recepcionista, query_string={**_periodo(7), **extra}))
        nombres = _nombres(libro["Reposición sugerida"])
        assert "Activo" in nombres
        assert not any(n.startswith("Viejo") for n in nombres)


# --- consumo, cobertura y reposición (con y sin datos suficientes) ------------------------------------------------------
def _ventas(insumo_id, entrada, dias_entrada, ventas):
    """Entrada inicial y ventas [(cantidad, días atrás)]; deja el stock del insumo coherente."""
    stock = Decimal(str(entrada))
    _mov(insumo_id, "ENTRADA", entrada, stock, dias_entrada)
    for cantidad, dias in ventas:
        stock -= Decimal(str(cantidad))
        _mov(insumo_id, "SALIDA_VENTA", -cantidad, stock, dias)
    db.session.get(Insumo, insumo_id).stock_actual = stock


def test_con_datos_suficientes_calcula_consumo_cobertura_y_reposicion(app, client, token_recepcionista, sede_demo):
    with app.app_context():
        insumo_id = _insumo(sede_demo.id, "Arroz", minimo=1)
        _ventas(insumo_id, 20, 9, [(6, 8), (6, 5), (6, 2)])   # 10 días de historial, 3 ventas, stock 2
        db.session.commit()

    libro = _libro(client.get(URL, headers=token_recepcionista, query_string=_periodo(9)))

    fila = _fila(libro["Resumen"], "Arroz", 2)
    assert fila[11].value == pytest.approx(1.8)                   # 18 kg / 10 días
    assert fila[12].value == pytest.approx(2 / 1.8)              # 1.1 días de cobertura
    assert fila[1].fill.fgColor.rgb not in (None, "00000000")     # menos de 3 días: resaltado
    repo = _fila(libro["Reposición sugerida"], "Arroz", 2)
    assert repo[7].value == pytest.approx(10.6)                  # 1.8 × 7 − 2


def test_con_una_sola_venta_la_cobertura_dice_pocos_datos_y_no_se_resalta_ni_repone(app, client, token_recepcionista, sede_demo):
    with app.app_context():
        insumo_id = _insumo(sede_demo.id, "Aceite", unidad="L", minimo=1)
        _ventas(insumo_id, 10, 6, [(9, 1)])                       # stock 1... sube a 6 abajo
        db.session.get(Insumo, insumo_id).stock_actual = Decimal("8")
        _mov(insumo_id, "ENTRADA", 7, 8, 0)
        db.session.commit()

    libro = _libro(client.get(URL, headers=token_recepcionista, query_string=_periodo(7)))

    fila = _fila(libro["Resumen"], "Aceite", 2)
    assert fila[12].value == "Pocos datos"
    assert fila[1].fill.fgColor.rgb not in ALERTAS                # un solo dato nunca dispara la alerta de cobertura
    assert "Aceite" not in _nombres(libro["Reposición sugerida"])


def test_el_consumo_de_un_insumo_nuevo_se_calcula_desde_su_primer_movimiento(app, client, token_recepcionista, sede_demo):
    with app.app_context():
        insumo_id = _insumo(sede_demo.id, "Sal", minimo=1)
        _ventas(insumo_id, 10, 2, [(3, 1)])                       # primer movimiento hace 2 días: 3 días de historial
        db.session.commit()

    libro = _libro(client.get(URL, headers=token_recepcionista, query_string=_periodo(30)))

    assert _fila(libro["Resumen"], "Sal", 2)[11].value == pytest.approx(1.0)   # 3 kg / 3 días, no 3 / 31


def test_cobertura_mayor_a_90_dias_muestra_mas_de_90(app, client, token_recepcionista, sede_demo):
    with app.app_context():
        insumo_id = _insumo(sede_demo.id, "Harina", minimo=1)
        _ventas(insumo_id, 1000, 9, [(1, 8), (1, 5), (1, 2)])
        db.session.commit()

    libro = _libro(client.get(URL, headers=token_recepcionista, query_string=_periodo(9)))

    assert _fila(libro["Resumen"], "Harina", 2)[12].value == "Más de 90"


def test_sin_consumo_la_cobertura_dice_sin_consumo(app, client, token_recepcionista, sede_demo):
    with app.app_context():
        _insumo(sede_demo.id, "Abundante", stock=100, minimo=1)
        db.session.commit()

    libro = _libro(client.get(URL, headers=token_recepcionista, query_string=_periodo(7)))

    assert _fila(libro["Resumen"], "Abundante", 2)[12].value == "Sin consumo"
    assert "Abundante" not in _nombres(libro["Reposición sugerida"])


def test_sin_datos_suficientes_repone_solo_bajo_el_minimo_con_dos_veces_el_minimo(app, client, token_recepcionista, sede_demo):
    with app.app_context():
        bajo = _insumo(sede_demo.id, "Bajo", minimo=5)
        _ventas(bajo, 10, 3, [(9, 1)])                            # stock 1, bajo el mínimo, una sola venta
        sobre = _insumo(sede_demo.id, "Holgado", minimo=5)
        _ventas(sobre, 20, 3, [(2, 1)])                           # stock 18, sobre el mínimo
        db.session.commit()

    libro = _libro(client.get(URL, headers=token_recepcionista, query_string=_periodo(7)))

    repo = _fila(libro["Reposición sugerida"], "Bajo", 2)
    assert repo[7].value == 9                                     # 5 × 2 − 1
    assert "Holgado" not in _nombres(libro["Reposición sugerida"])


def test_reglas_puras_de_cobertura_y_reposicion():
    from app.modules.inventario.domain import cobertura_visible, datos_suficientes, dias_con_historial, necesita_reposicion, reposicion_sugerida
    from datetime import date

    assert dias_con_historial(None, date(2026, 11, 17)) == 1
    assert dias_con_historial(date(2026, 11, 17), date(2026, 11, 17)) == 1
    assert dias_con_historial(date(2026, 11, 11), date(2026, 11, 17)) == 7
    assert datos_suficientes(7, 3, Decimal("1")) and not datos_suficientes(6, 3, Decimal("1")) and not datos_suficientes(7, 2, Decimal("1"))
    assert cobertura_visible(Decimal("5"), Decimal("0"), False) == (None, "Sin consumo")
    assert cobertura_visible(Decimal("5"), Decimal("1"), False) == (None, "Pocos datos")
    assert cobertura_visible(Decimal("5"), Decimal("1"), True) == (Decimal("5"), None)
    assert cobertura_visible(Decimal("91"), Decimal("1"), True)[1] == "Más de 90"
    assert not necesita_reposicion(Decimal("10"), Decimal("1"), Decimal("1"), suficientes=False)
    assert necesita_reposicion(Decimal("10"), Decimal("1"), Decimal("1"), suficientes=True)
    assert reposicion_sugerida(Decimal("2"), Decimal("5"), Decimal("4"), suficientes=True) == Decimal("9.000")
    assert reposicion_sugerida(Decimal("2"), Decimal("5"), Decimal("4"), suficientes=False) == Decimal("3.000")   # 4 × 2 − 5
    assert reposicion_sugerida(Decimal("2"), Decimal("50"), Decimal("4"), suficientes=False) == Decimal("0.000")


# --- desactivados: por defecto nunca; solo con incluir_desactivados ----------------------------------------------------------
def test_los_desactivados_no_aparecen_por_defecto_ni_con_movimientos_en_el_periodo(client, token_recepcionista, con_desactivados):
    libro = _libro(client.get(URL, headers=token_recepcionista, query_string=_periodo(7)))

    assert _fila(libro["Resumen"], "Activo", 2) is not None
    assert _fila_o_nada(libro["Resumen"], "Viejo sin movimientos") is None
    assert _fila_o_nada(libro["Resumen"], "Viejo con movimientos") is None
    texto_kardex = " ".join(str(c.value) for f in libro["Kardex"].iter_rows() for c in f if c.value)
    assert "Viejo" not in texto_kardex
    assert not any(n.startswith("Viejo") for n in _nombres(libro["Reposición sugerida"]))
    # La hoja «Movimientos» tampoco lista movimientos de insumos desactivados, aunque ocurrieran en el periodo.
    assert not any(str(f[2].value).startswith("Viejo") for f in libro["Movimientos"].iter_rows(min_row=2))


def test_con_incluir_desactivados_aparecen_con_estado_desactivado_sin_alerta(client, token_recepcionista, con_desactivados):
    libro = _libro(client.get(URL, headers=token_recepcionista, query_string={**_periodo(7), "incluir_desactivados": "true"}))

    for nombre in ("Viejo sin movimientos", "Viejo con movimientos"):
        fila = _fila(libro["Resumen"], nombre, 2)
        assert fila[10].value == "Desactivado"
        assert all(c.fill.fgColor.rgb not in ALERTAS for c in fila[:15])
    assert "Viejo con movimientos" in " ".join(str(c.value) for f in libro["Kardex"].iter_rows() for c in f if c.value)
    assert _nombres(libro["Movimientos"]) == ["Viejo con movimientos"]
