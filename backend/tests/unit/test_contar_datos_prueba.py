"""Script de solo lectura `scripts/contar_datos_prueba.py` (funciones puras y conexión simulada)."""
import importlib.util
from pathlib import Path

RUTA = Path(__file__).resolve().parents[2] / "scripts" / "contar_datos_prueba.py"
_spec = importlib.util.spec_from_file_location("contar_datos_prueba", RUTA)
script = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(script)


class _Resultado:
    def __init__(self, filas):
        self._filas = filas

    def fetchall(self):
        return self._filas


class ConexionFalsa:
    """Registra el SQL recibido y responde según la consulta."""

    def __init__(self):
        self.sqls = []

    def execute(self, sentencia):
        sql = str(sentencia)
        self.sqls.append(sql)
        if sql.startswith("SELECT DATABASE()"):
            return _Resultado([("raiz_andina_e2e",)])
        if "FROM pedidos GROUP BY" in sql:
            return _Resultado([("RECIBIDO", 3), ("ENTREGADO", 2)])
        if "FROM sedes" in sql:
            return _Resultado([(5, 3)])
        if "FROM usuarios" in sql:
            return _Resultado([("superadmin@raizandina.pe",), ("cliente.e2e@x.pe",), ("real@unsch.edu.pe",)])
        if "information_schema.TABLES" in sql:
            return _Resultado([("pedidos",), ("sedes",)])
        if sql.startswith("SELECT COUNT(*) FROM `pedidos`"):
            return _Resultado([(5,)])
        if sql.startswith("SELECT COUNT(*) FROM `sedes`"):
            return _Resultado([(5,)])
        raise AssertionError(f"consulta inesperada: {sql}")


def test_clasifica_cuentas():
    r = script.clasificar_cuentas(["a@raizandina.pe", "X.E2E@foo.pe", "yo@unsch.edu.pe", None])
    assert r == {"semilla": 1, "e2e": 1, "otras": 2}


def test_recolecta_solo_con_select():
    con = ConexionFalsa()
    base, pedidos, sedes, cuentas, filas = script.recolectar(con)
    assert base == "raiz_andina_e2e"
    assert pedidos == {"RECIBIDO": 3, "ENTREGADO": 2}
    assert sedes == (5, 3)
    assert cuentas == {"semilla": 1, "e2e": 1, "otras": 1}
    assert filas == {"pedidos": 5, "sedes": 5}
    assert con.sqls and all(s.lstrip().upper().startswith("SELECT") for s in con.sqls)


def test_informe_muestra_totales_y_no_contiene_credenciales():
    texto = script.formatear_informe("raiz_andina_dev", {"RECIBIDO": 3, "ENTREGADO": 2}, (5, 3),
                                     {"semilla": 10, "e2e": 0, "otras": 1}, {"pedidos": 5})
    assert "Base conectada: raiz_andina_dev" in texto
    assert "TOTAL" in texto and "inactivas=2" in texto
    assert "mysql" not in texto.lower() and "password" not in texto.lower()


def test_informe_sin_pedidos():
    texto = script.formatear_informe("raiz_andina_dev", {}, (3, 3), {"semilla": 10, "e2e": 0, "otras": 0}, {})
    assert "(sin pedidos)" in texto


def test_se_niega_en_produccion(monkeypatch, capsys):
    monkeypatch.setenv("FLASK_ENV", "production")
    assert script.main() == 2
    assert "produc" in capsys.readouterr().out
