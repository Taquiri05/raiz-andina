"""Formatos peruanos: celular (9 dígitos, empieza con 9, prefijo +51 opcional), DNI y RUC."""
import pytest
from marshmallow import ValidationError

from app.core.domain.peru import (
    normalizar_celular,
    normalizar_dni,
    normalizar_ruc,
    normalizar_telefono_sede,
)
from app.core.presentation.campos_peru import CelularPeru
from app.schemas.invitado_schema import InvitadoSchema


@pytest.mark.parametrize(
    "entrada",
    ["987654321", "987 654 321", "987-654-321", "+51 987 654 321", "51987654321", "0051987654321", " (987) 654 321 "],
)
def test_celular_valido_se_normaliza_a_nueve_digitos(entrada):
    assert normalizar_celular(entrada) == "987654321"


@pytest.mark.parametrize(
    "entrada",
    ["", None, "87654321", "887654321", "9876543210", "+52 987654321", "abc987654", "111111111", "98765432a", "+51 87654321"],
)
def test_celular_invalido(entrada):
    assert normalizar_celular(entrada) is None


def test_telefono_de_sede_acepta_celular_o_fijo():
    assert normalizar_telefono_sede("966 123 456") == "966123456"
    assert normalizar_telefono_sede("(066) 312 345") == "066312345"
    assert normalizar_telefono_sede("66312345") == "066312345"
    assert normalizar_telefono_sede("12345") is None


def test_dni_y_ruc():
    assert normalizar_dni("12 345 678") == "12345678"
    assert normalizar_dni("1234567") is None
    assert normalizar_ruc("20123456789") == "20123456789"
    assert normalizar_ruc("30123456789") is None
    assert normalizar_ruc("2012345678") is None


def test_campo_celular_devuelve_el_valor_normalizado_y_mensaje_en_espanol():
    class Esquema(InvitadoSchema):
        pass

    datos = Esquema().load({"invitado_nombre": "Rosa", "invitado_telefono": "+51 987 654 321", "invitado_email": "r@x.pe"})
    assert datos["invitado_telefono"] == "987654321"
    with pytest.raises(ValidationError) as error:
        Esquema().load({"invitado_nombre": "Rosa", "invitado_telefono": "12345", "invitado_email": "r@x.pe"})
    assert "9 dígitos" in error.value.messages["invitado_telefono"][0]


def test_campo_opcional_vacio_es_none():
    assert CelularPeru(allow_none=True).deserialize("  ") is None
