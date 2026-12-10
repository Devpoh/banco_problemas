"""El formulario de la solicitud de tesis: qué es obligatorio y los largos máximos."""

import pytest
from django.utils import timezone

from banco.problemas.formularios_solicitudes import LiberarForm, ResolverForm, SolicitudForm
from banco.problemas.models import MAX_NOMBRE, MAX_TITULO
from banco.problemas.validadores import MAX_REFERENCIA, MIN_ANIO_TESIS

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


# --- liberar y resolver ---


def test_liberar_exige_confirmar() -> None:
    assert LiberarForm({"confirmar": "on"}).is_valid()
    formulario = LiberarForm({})
    assert not formulario.is_valid()
    assert list(formulario.errors) == ["confirmar"]


def test_resolver_entrega_el_anio_como_numero_y_la_referencia_sin_espacios() -> None:
    formulario = ResolverForm({"anio": "2025", "referencia": "  Biblioteca UCI  "})
    assert formulario.is_valid()
    assert formulario.cleaned_data == {"anio": 2025, "referencia": "Biblioteca UCI"}


@pytest.mark.parametrize("campo", ["anio", "referencia"])
def test_resolver_exige_anio_y_referencia(campo: str) -> None:
    formulario = ResolverForm({"anio": "2025", "referencia": "x", campo: ""})
    assert not formulario.is_valid()
    assert list(formulario.errors) == [campo]


def test_resolver_respeta_los_bordes_del_anio_minimo_y_del_largo() -> None:
    assert ResolverForm({"anio": MIN_ANIO_TESIS, "referencia": "ñ" * MAX_REFERENCIA}).is_valid()
    corto = ResolverForm({"anio": MIN_ANIO_TESIS - 1, "referencia": "x"})
    largo = ResolverForm({"anio": MIN_ANIO_TESIS, "referencia": "x" * (MAX_REFERENCIA + 1)})
    assert not corto.is_valid()
    assert not largo.is_valid()
    assert (list(corto.errors), list(largo.errors)) == (["anio"], ["referencia"])


def test_el_campo_del_anio_no_deja_teclear_un_anio_futuro() -> None:
    html = str(ResolverForm()["anio"])
    assert f'max="{timezone.localdate().year}"' in html
    assert f'min="{MIN_ANIO_TESIS}"' in html
