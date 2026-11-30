"""El verificador distingue un pago del sandbox de uno simulado o real."""
import pytest

from scripts.verificar_sandbox_mp import evaluar_pago, main, tipo_de_credencial

CONSULTA = {"id": 123456, "live_mode": False, "external_reference": "RA-1", "transaction_amount": 38.5}


def _cumple(**cambios):
    datos = {"mp_payment_id": "123456", "monto_local": "38.50", "codigo_pedido": "RA-1", "consulta": CONSULTA}
    datos.update(cambios)
    return all(correcto for _, correcto in evaluar_pago(**datos))


def test_pago_de_sandbox_cumple():
    assert _cumple()


@pytest.mark.parametrize("cambios", [
    {"mp_payment_id": "dev-abc123"},
    {"mp_payment_id": None},
    {"consulta": None},
    {"consulta": {**CONSULTA, "live_mode": True}},
    {"consulta": {k: v for k, v in CONSULTA.items() if k != "live_mode"}},
    {"consulta": {**CONSULTA, "id": 999}},
    {"consulta": {**CONSULTA, "external_reference": "RA-2"}},
    {"consulta": {**CONSULTA, "transaction_amount": 1}},
])
def test_simulado_real_o_ajeno_no_cumple(cambios):
    assert not _cumple(**cambios)


@pytest.mark.parametrize("token,esperado", [
    (None, "AUSENTE"), ("", "AUSENTE"), ("TEST-ficticio", "TEST-"), ("APP_USR-ficticio", "APP_USR-"), ("otro", "DESCONOCIDO"),
])
def test_tipo_de_credencial_no_devuelve_el_valor(token, esperado):
    assert tipo_de_credencial(token) == esperado


def test_se_niega_fuera_de_desarrollo(monkeypatch, capsys):
    monkeypatch.setenv("FLASK_ENV", "production")
    assert main(["previo"]) == 2
    assert "RESGUARDO" in capsys.readouterr().out
