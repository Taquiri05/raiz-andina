"""Catálogo de cupones y niveles del programa (HU-43, RF-FID-05): solo el Súper Administrador."""
import pytest

from app.models.fidelizacion import CatalogoCupon, CuentaFidelizacion
from app.models.usuario import Usuario
from app.core.domain.tiempo import ahora_columna

BASE = "/api/admin/fidelizacion"
ITEM = {"nombre": "S/ 15", "puntos_requeridos": 250, "tipo_descuento": "MONTO", "valor": "15.00",
        "monto_minimo_pedido": "40.00", "vigencia_dias": 20, "nivel_minimo": "PLATA"}


class TestAutorizacion:
    @pytest.mark.parametrize("metodo,ruta", [
        ("get", "/catalogo"), ("post", "/catalogo"), ("put", "/catalogo/1"), ("patch", "/catalogo/1/estado"),
        ("get", "/niveles"), ("put", "/niveles"),
    ])
    def test_solo_el_super_admin(self, client, token_recepcionista, token_cliente, token_cocina, ruta, metodo):
        llamar = getattr(client, metodo)
        assert llamar(BASE + ruta).status_code == 401
        for cabecera in (token_recepcionista, token_cliente, token_cocina):
            assert llamar(BASE + ruta, headers=cabecera).status_code == 403


class TestCatalogo:
    def test_crear_editar_y_desactivar_un_cupon(self, client, token_admin, token_cliente):
        creado = client.post(f"{BASE}/catalogo", headers=token_admin, json=ITEM)
        assert creado.status_code == 201
        item = creado.get_json()
        assert item["activo"] is True and item["nivel_minimo"] == "PLATA" and item["valor"] == 15.0

        editado = client.put(f"{BASE}/catalogo/{item['id']}", headers=token_admin,
                             json={"nombre": "S/ 15 editado", "puntos_requeridos": 300})
        assert editado.status_code == 200
        assert editado.get_json()["nombre"] == "S/ 15 editado" and editado.get_json()["valor"] == 15.0

        apagado = client.patch(f"{BASE}/catalogo/{item['id']}/estado", headers=token_admin, json={"activo": False})
        assert apagado.get_json()["activo"] is False
        assert [i["id"] for i in client.get(f"{BASE}/catalogo", headers=token_admin).get_json()] == [item["id"]]
        # Desactivado: el cliente ya no lo ve en el catálogo.
        assert client.get("/api/fidelizacion/catalogo", headers=token_cliente).get_json() == []

    @pytest.mark.parametrize("cambio", [
        {"puntos_requeridos": 0}, {"valor": "0"}, {"tipo_descuento": "REGALO"}, {"vigencia_dias": 0},
        {"nombre": "x"}, {"nivel_minimo": "DIAMANTE"}, {"tipo_descuento": "PORCENTAJE", "valor": "150"},
    ])
    def test_rechaza_datos_invalidos(self, client, token_admin, cambio):
        assert client.post(f"{BASE}/catalogo", headers=token_admin, json={**ITEM, **cambio}).status_code == 400
        assert CatalogoCupon.query.count() == 0

    def test_un_porcentaje_no_puede_pasar_de_100_al_editar(self, client, token_admin):
        item = client.post(f"{BASE}/catalogo", headers=token_admin,
                           json={**ITEM, "tipo_descuento": "PORCENTAJE", "valor": "20"}).get_json()
        assert client.put(f"{BASE}/catalogo/{item['id']}", headers=token_admin, json={"valor": "101"}).status_code == 400

    def test_editar_o_cambiar_estado_de_un_item_inexistente_da_404(self, client, token_admin):
        assert client.put(f"{BASE}/catalogo/999", headers=token_admin, json={"nombre": "Fantasma"}).status_code == 404
        assert client.patch(f"{BASE}/catalogo/999/estado", headers=token_admin, json={"activo": True}).status_code == 404
        assert client.patch(f"{BASE}/catalogo/1/estado", headers=token_admin, json={"activo": "si"}).status_code == 400

    def test_los_cambios_del_catalogo_quedan_en_la_auditoria(self, client, token_admin):
        item = client.post(f"{BASE}/catalogo", headers=token_admin, json=ITEM).get_json()
        client.put(f"{BASE}/catalogo/{item['id']}", headers=token_admin, json={"puntos_requeridos": 999})
        cuerpo = client.get("/api/admin/auditoria", headers=token_admin).get_json()
        filas = cuerpo.get("items", cuerpo) if isinstance(cuerpo, dict) else cuerpo
        acciones = {(f["accion"], f["entidad"]) for f in filas}
        assert ("CREAR", "catalogo_cupones") in acciones and ("EDITAR", "catalogo_cupones") in acciones


class TestNiveles:
    def test_lee_los_valores_por_defecto(self, client, token_admin):
        assert client.get(f"{BASE}/niveles", headers=token_admin).get_json() == {
            "puntos_por_sol": 1.0, "nivel_plata_min": 500, "nivel_oro_min": 1500,
            "multiplicador_plata": 1.25, "multiplicador_oro": 1.5,
        }

    def test_cambia_umbrales_y_multiplicadores_y_se_reflejan_para_el_cliente(self, client, token_admin, token_cliente):
        respuesta = client.put(f"{BASE}/niveles", headers=token_admin,
                               json={"nivel_plata_min": 200, "nivel_oro_min": 800, "multiplicador_oro": "2"})
        assert respuesta.status_code == 200
        assert respuesta.get_json()["nivel_plata_min"] == 200 and respuesta.get_json()["multiplicador_oro"] == 2.0
        mi = client.get("/api/fidelizacion/mi-cuenta", headers=token_cliente).get_json()
        assert mi["puntos_faltantes"] == 200
        assert [n["desde"] for n in mi["niveles"]] == [0, 200, 800] and mi["niveles"][2]["multiplicador"] == 2.0

    @pytest.mark.parametrize("datos,campo", [
        ({"nivel_plata_min": 900, "nivel_oro_min": 900}, "nivel_oro_min"),
        ({"nivel_plata_min": 2000}, "nivel_oro_min"),
        ({"multiplicador_plata": "1.8", "multiplicador_oro": "1.2"}, "multiplicador_oro"),
        ({"multiplicador_plata": "0.5"}, None),
        ({"puntos_por_sol": "0"}, None),
        ({"nivel_plata_min": "abc"}, None),
    ])
    def test_rechaza_combinaciones_incoherentes_sin_guardar_nada(self, client, token_admin, datos, campo):
        respuesta = client.put(f"{BASE}/niveles", headers=token_admin, json=datos)
        assert respuesta.status_code == 400
        if campo:
            assert respuesta.get_json()["campo"] == campo
        assert client.get(f"{BASE}/niveles", headers=token_admin).get_json()["nivel_plata_min"] == 500

    def test_el_cambio_de_umbrales_recalcula_las_cuentas_al_guardar_y_la_tarea_diaria_queda_de_respaldo(
        self, client, session, token_admin
    ):
        from app.modules.fidelizacion.presentation.jobs import recalcular_niveles
        from app.models.fidelizacion import MovimientoPuntos

        cliente = Usuario(nombre="C", email="c@prueba.com", rol="CLIENTE", activo=True)
        cliente.set_password("Cliente123!")
        session.add(cliente)
        session.flush()
        session.add(CuentaFidelizacion(usuario_id=cliente.id, saldo_puntos=300, puntos_12_meses=300,
                                       nivel="BRONCE", updated_at=ahora_columna()))
        session.add(MovimientoPuntos(usuario_id=cliente.id, tipo="GANADO", puntos=300, created_at=ahora_columna()))
        session.commit()
        assert client.put(f"{BASE}/niveles", headers=token_admin, json={"nivel_plata_min": 250}).status_code == 200
        session.expire_all()
        assert session.get(CuentaFidelizacion, cliente.id).nivel == "PLATA"  # sin esperar a las 03:00
        assert recalcular_niveles()["niveles_cambiados"] == 0  # el respaldo no encuentra nada pendiente

    def test_los_cambios_de_niveles_quedan_en_la_auditoria(self, client, token_admin):
        client.put(f"{BASE}/niveles", headers=token_admin, json={"nivel_plata_min": 300})
        cuerpo = client.get("/api/admin/auditoria", headers=token_admin).get_json()
        filas = cuerpo.get("items", cuerpo) if isinstance(cuerpo, dict) else cuerpo
        assert ("EDITAR", "fidelizacion_niveles") in {(f["accion"], f["entidad"]) for f in filas}
