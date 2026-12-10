"""Nombre y apellidos: obligatorios, sin correos dentro y con el mismo trato al registrarse."""

import pytest

from banco.cuentas.formularios_nombre import MAX_NOMBRE, NombreForm, RegistroForm

CAMPOS = ("first_name", "last_name")


def datos(**cambios: str) -> dict[str, str]:
    return {"first_name": "Íñigo", "last_name": "Núñez Peña", **cambios}


def test_acepta_tildes_y_enes_y_quita_los_espacios_de_los_bordes() -> None:
    formulario = NombreForm(datos(first_name="  Íñigo  "))
    assert formulario.is_valid(), formulario.errors
    assert formulario.cleaned_data == {"first_name": "Íñigo", "last_name": "Núñez Peña"}


@pytest.mark.parametrize("campo", CAMPOS)
@pytest.mark.parametrize("valor", ["", "   "])
def test_nombre_y_apellidos_son_obligatorios(campo: str, valor: str) -> None:
    formulario = NombreForm(datos(**{campo: valor}))
    assert list(formulario.errors) == [campo]


@pytest.mark.parametrize("campo", CAMPOS)
def test_un_correo_no_sirve_como_nombre(campo: str) -> None:
    formulario = NombreForm(datos(**{campo: "ana@ejemplo.cu"}))
    assert "no tu correo" in formulario.errors[campo][0]


@pytest.mark.parametrize("campo", CAMPOS)
def test_el_largo_maximo_entra_y_uno_mas_no(campo: str) -> None:
    assert NombreForm(datos(**{campo: "ñ" * MAX_NOMBRE})).is_valid()
    assert list(NombreForm(datos(**{campo: "ñ" * (MAX_NOMBRE + 1)})).errors) == [campo]


def test_el_registro_pide_el_nombre_antes_que_el_correo() -> None:
    assert RegistroForm.field_order[:3] == ["first_name", "last_name", "email"]
    assert set(CAMPOS) <= set(RegistroForm.base_fields)


def test_el_navegador_sabe_autocompletar_cada_campo() -> None:
    formulario = NombreForm()
    assert 'autocomplete="given-name"' in str(formulario["first_name"])
    assert 'autocomplete="family-name"' in str(formulario["last_name"])
