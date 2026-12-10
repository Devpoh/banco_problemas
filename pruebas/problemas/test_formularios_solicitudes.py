"""El formulario de la solicitud de tesis: qué es obligatorio y los largos máximos."""

import pytest

from banco.problemas.formularios_solicitudes import SolicitudForm
from banco.problemas.models import MAX_NOMBRE, MAX_TITULO

DATOS = {"titulo_tesis": "Modelo para series", "tutor": "Dra. Núñez", "segundo_nombre": "Óscar"}


def test_con_todos_los_datos_es_valido_y_conserva_los_acentos() -> None:
    formulario = SolicitudForm(DATOS)
    assert formulario.is_valid()
    assert formulario.cleaned_data == DATOS


def test_el_segundo_nombre_es_opcional() -> None:
    formulario = SolicitudForm({**DATOS, "segundo_nombre": ""})
    assert formulario.is_valid()
    assert formulario.cleaned_data["segundo_nombre"] == ""


@pytest.mark.parametrize("campo", ["titulo_tesis", "tutor"])
def test_el_titulo_de_la_tesis_y_el_tutor_son_obligatorios(campo: str) -> None:
    formulario = SolicitudForm({**DATOS, campo: ""})
    assert not formulario.is_valid()
    assert list(formulario.errors) == [campo]


@pytest.mark.parametrize(
    ("campo", "maximo"),
    [("titulo_tesis", MAX_TITULO), ("tutor", MAX_NOMBRE), ("segundo_nombre", MAX_NOMBRE)],
)
def test_cada_texto_admite_justo_su_largo_maximo_y_ni_uno_mas(campo: str, maximo: int) -> None:
    assert SolicitudForm({**DATOS, campo: "a" * maximo}).is_valid()
    formulario = SolicitudForm({**DATOS, campo: "a" * (maximo + 1)})
    assert not formulario.is_valid()
    assert list(formulario.errors) == [campo]
