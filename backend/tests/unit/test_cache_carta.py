"""ESC-01: caché Redis por sede para la carta pública."""

from app.extensions import get_redis
from app.services import carta_service


def test_segunda_lectura_de_carta_por_sede_no_consulta_mysql(
    app, categoria_pollos, platillo_visible, sede_demo, monkeypatch
):
    with app.app_context():
        primera = carta_service.listar_categorias_publicas(sede_demo.id)
        assert primera

        def no_debe_consultar_mysql(_sede_id):
            raise AssertionError("un acierto de caché no debe consultar MySQL")

        monkeypatch.setattr(carta_service, "_consultar_carta_publica_sede", no_debe_consultar_mysql)
        segunda = carta_service.listar_categorias_publicas(sede_demo.id)

        assert segunda == primera
        metricas = carta_service.metricas_cache_carta()
        assert metricas["aciertos"] == 1
        assert metricas["fallos"] == 1


def test_modificar_producto_invalida_solo_la_cache_de_su_sede(
    app, categoria_pollos, platillo_visible, platillo_otra_sede, sede_demo, sede_otra
):
    with app.app_context():
        carta_service.listar_categorias_publicas(sede_demo.id)
        carta_service.listar_categorias_publicas(sede_otra.id)
        redis = get_redis()
        clave_sede_demo = carta_service._clave_cache_carta(sede_demo.id)
        clave_sede_otra = carta_service._clave_cache_carta(sede_otra.id)
        assert redis.get(clave_sede_demo) is not None
        assert redis.get(clave_sede_otra) is not None

        carta_service.actualizar_platillo(platillo_visible.id, {"precio": 39.90})

        assert redis.get(clave_sede_demo) is None
        assert redis.get(clave_sede_otra) is not None


def test_cache_de_una_sede_nunca_devuelve_productos_de_otra(
    app, categoria_pollos, platillo_visible, platillo_otra_sede, sede_demo, sede_otra
):
    with app.app_context():
        carta_sede_uno = carta_service.listar_categorias_publicas(sede_demo.id)
        carta_sede_dos = carta_service.listar_categorias_publicas(sede_otra.id)

        nombres_sede_uno = {p["nombre"] for categoria in carta_sede_uno for p in categoria["platillos"]}
        nombres_sede_dos = {p["nombre"] for categoria in carta_sede_dos for p in categoria["platillos"]}

        assert "1/4 Pollo a la Brasa" in nombres_sede_uno
        assert "Especialidad Sede 2" not in nombres_sede_uno
        assert "Especialidad Sede 2" in nombres_sede_dos
        assert "1/4 Pollo a la Brasa" not in nombres_sede_dos
