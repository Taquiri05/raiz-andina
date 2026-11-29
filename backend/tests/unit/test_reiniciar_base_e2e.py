"""Resguardos de `scripts/reiniciar_base_e2e.py` con dobles (no toca ninguna base real)."""
import importlib.util
from pathlib import Path

import pytest

RUTA = Path(__file__).resolve().parents[2] / "scripts" / "reiniciar_base_e2e.py"
_spec = importlib.util.spec_from_file_location("reiniciar_base_e2e", RUTA)
script = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(script)


class _Res:
    def __init__(self, filas):
        self._f = filas

    def fetchone(self):
        return self._f[0]

    def fetchall(self):
        return self._f


class ConexionFalsa:
    def __init__(self, base="raiz_andina_e2e", tablas=("pedidos", "sedes")):
        self.base, self.tablas, self.sqls = base, tablas, []

    def execute(self, sql):
        self.sqls.append(sql)
        if sql.startswith("SELECT DATABASE()"):
            return _Res([(self.base,)])
        if "information_schema.TABLES" in sql:
            return _Res([(t,) for t in self.tablas])
        return _Res([(None,)])

    def destructivas(self):
        return [s for s in self.sqls if s.startswith(("DROP", "SET FOREIGN_KEY_CHECKS = 0"))]


def test_reinicio_normal_borra_tablas_migra_y_siembra_en_orden():
    con, pasos = ConexionFalsa(), []
    borradas = script.reiniciar(con, "localhost", lambda: pasos.append("migrar"), lambda: pasos.append("sembrar"))
    assert borradas == 2 and pasos == ["migrar", "sembrar"]
    assert "DROP TABLE IF EXISTS `pedidos`" in con.sqls and "DROP TABLE IF EXISTS `sedes`" in con.sqls


def test_se_niega_si_la_conexion_apunta_a_otra_base_y_no_ejecuta_nada_destructivo():
    for otra in ("raiz_andina_dev", "raiz_andina_verif", "raiz_andina", None):
        con, pasos = ConexionFalsa(base=otra), []
        with pytest.raises(script.ReinicioNoPermitido):
            script.reiniciar(con, "localhost", lambda: pasos.append("m"), lambda: pasos.append("s"))
        assert con.destructivas() == [] and pasos == []


@pytest.mark.parametrize("host", ["db.ejemplo.com", "10.0.0.5", "", None])
def test_rechaza_host_no_local(host):
    con = ConexionFalsa()
    with pytest.raises(script.ReinicioNoPermitido):
        script.reiniciar(con, host, lambda: None, lambda: None)
    assert con.destructivas() == []


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1", "::1", "LOCALHOST"])
def test_acepta_hosts_locales(host):
    script.verificar_host_local(host)


def test_la_base_se_comprueba_antes_de_cada_sentencia_destructiva():
    """Si la conexión cambiara de base a mitad de camino, el siguiente DROP no se ejecuta."""
    class Cambia(ConexionFalsa):
        def execute(self, sql):
            r = super().execute(sql)
            if sql.startswith("DROP TABLE IF EXISTS `pedidos`"):
                self.base = "raiz_andina_dev"
            return r

    con = Cambia(tablas=("pedidos", "sedes", "mesa"))
    with pytest.raises(script.ReinicioNoPermitido):
        script.borrar_tablas(con)
    assert "DROP TABLE IF EXISTS `sedes`" not in con.sqls
    assert "SET FOREIGN_KEY_CHECKS = 1" in con.sqls  # se restablece aunque falle


def test_nunca_ejecuta_drop_database():
    con = ConexionFalsa()
    with pytest.raises(script.ReinicioNoPermitido):
        script._ejecutar_destructiva(con, "DROP DATABASE raiz_andina_e2e")
    assert not any("DROP DATABASE" in s.upper() for s in con.sqls)
    script.reiniciar(con, "localhost", lambda: None, lambda: None)
    assert not any("DROP DATABASE" in s.upper() for s in con.sqls)


@pytest.mark.parametrize(
    "destino,parciales,permitido",
    [
        ("\x60raiz\\_andina\\_e2e\x60.*", False, True),
        ("\x60raiz_andina_e2e\x60.*", True, True),
        ("\x60raiz_andina_e2e\x60.*", False, False),
        ("\x60raiz\\_andina\\_dev\x60.*", False, False),
        ("*.*", False, False),
    ],
)
def test_privilegios_se_limitan_al_esquema_exacto(destino, parciales, permitido):
    class ConexionConGrants:
        def execute(self, sql):
            if sql.startswith("SELECT CURRENT_USER"):
                return _Res([("usuario_de_prueba@localhost", parciales)])
            return _Res([
                ("GRANT USAGE ON *.* TO usuario_de_prueba",),
                (f"GRANT ALL PRIVILEGES ON {destino} TO usuario_de_prueba",),
            ])

    if permitido:
        script.verificar_grants(ConexionConGrants())
    else:
        with pytest.raises(script.ReinicioNoPermitido):
            script.verificar_grants(ConexionConGrants())


def test_main_se_niega_en_produccion(monkeypatch, capsys):
    monkeypatch.setenv("FLASK_ENV", "production")
    assert script.main() == 2
    assert "produc" in capsys.readouterr().out
