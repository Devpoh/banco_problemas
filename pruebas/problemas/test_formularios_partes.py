"""El formulario de partes: lo que sugiere el autor y lo que fija quien revisa."""

import pytest

from banco.problemas.flujo import ERROR_BORRAR_CON_SOLICITUDES, ERROR_BORRAR_PARTE
from banco.problemas.formularios_partes import MAX_PARTES, filas_de, formulario_de_partes
from banco.problemas.models import Problema
from banco.problemas.servicios_partes import FilaParte
from pruebas.problemas.ayudas import (
    crear_autor,
    crear_parte,
    crear_problema,
    crear_solicitud,
    crear_tesista,
    datos_partes,
)

pytestmark = pytest.mark.django_db


def test_el_nivel_de_una_parte_ofrece_sin_clasificar_y_los_tres_niveles() -> None:
    formulario = formulario_de_partes(Problema())
    assert list(formulario.empty_form.fields["nivel"].choices) == [
        ("", "Sin clasificar"),
        ("pregrado", "Pregrado"),
        ("maestria", "Maestría"),
        ("doctorado", "Doctorado"),
    ]


def test_un_problema_nuevo_ofrece_filas_en_blanco_para_sugerir() -> None:
    formulario = formulario_de_partes(Problema())
    assert len(formulario.forms) == 3
    assert all(f.initial == {} for f in formulario.forms)


def test_sin_partes_la_primera_sale_con_el_titulo_del_problema() -> None:
    problema = crear_problema(crear_autor(), titulo="Predicción de apagones")
    formulario = formulario_de_partes(problema, sugerir_titulo=True)
    assert formulario.forms[0].initial == {"titulo": "Predicción de apagones"}
    assert formulario.forms[1].initial == {}


def test_con_partes_no_se_repite_el_titulo_del_problema() -> None:
    problema = crear_problema(crear_autor(), titulo="Predicción de apagones")
    crear_parte(problema, titulo="Existente")
    formulario = formulario_de_partes(problema)
    assert [f.initial.get("titulo") for f in formulario.forms] == ["Existente", None, None, None]


def test_solo_una_parte_libre_y_sin_solicitudes_se_puede_borrar() -> None:
    problema = crear_problema(crear_autor())
    crear_parte(problema, titulo="Libre")
    crear_solicitud(crear_parte(problema, titulo="Pedida"), crear_tesista())
    crear_parte(problema, titulo="Ocupada", estado="en_desarrollo")
    filas = formulario_de_partes(problema).initial_forms
    assert [fila.motivo_sin_borrado for fila in filas] == [
        "",
        ERROR_BORRAR_CON_SOLICITUDES.format(titulo="Pedida"),
        ERROR_BORRAR_PARTE.format(titulo="Ocupada", estado="en desarrollo"),
    ]


def test_las_filas_sin_tocar_no_son_partes() -> None:
    formulario = formulario_de_partes(Problema(), datos_partes({}, {}, {}))
    assert formulario.is_valid(), formulario.errors
    assert filas_de(formulario) == []


def test_una_parte_sugerida_sin_nivel_es_valida() -> None:
    formulario = formulario_de_partes(
        Problema(), datos_partes({"titulo": "Primera", "descripcion": "Algo", "nivel": ""})
    )
    assert formulario.is_valid(), formulario.errors
    assert filas_de(formulario) == [FilaParte(id=None, titulo="Primera", descripcion="Algo")]


def test_una_parte_sin_titulo_se_rechaza_si_trae_algo_mas() -> None:
    formulario = formulario_de_partes(Problema(), datos_partes({"titulo": "", "nivel": "maestria"}))
    assert not formulario.is_valid()
    assert "titulo" in formulario.forms[0].errors


def test_un_nivel_inventado_se_rechaza() -> None:
    formulario = formulario_de_partes(
        Problema(), datos_partes({"titulo": "Primera", "nivel": "inventado"})
    )
    assert not formulario.is_valid()
    assert "nivel" in formulario.forms[0].errors


def test_el_maximo_de_partes_es_el_limite_y_uno_mas_se_rechaza() -> None:
    justas = [{"titulo": f"Parte {n}", "nivel": "pregrado"} for n in range(MAX_PARTES)]
    assert formulario_de_partes(Problema(), datos_partes(*justas)).is_valid()
    de_mas = [*justas, {"titulo": "Una más", "nivel": "pregrado"}]
    assert not formulario_de_partes(Problema(), datos_partes(*de_mas)).is_valid()


def test_corregir_borrar_y_añadir_se_traducen_en_filas() -> None:
    problema = crear_problema(crear_autor())
    existente = crear_parte(problema, titulo="Vieja", nivel="pregrado")
    sobrante = crear_parte(problema, titulo="Sobra")
    formulario = formulario_de_partes(
        problema,
        datos_partes(
            {"id": existente.pk, "problema": problema.pk, "titulo": "Nueva", "nivel": "maestria"},
            {"id": sobrante.pk, "problema": problema.pk, "titulo": "Sobra", "DELETE": "on"},
            {"titulo": "Añadida", "nivel": "doctorado"},
            iniciales=2,
        ),
    )
    assert formulario.is_valid(), formulario.errors
    assert filas_de(formulario) == [
        FilaParte(id=existente.pk, titulo="Nueva", nivel="maestria"),
        FilaParte(id=sobrante.pk, borrar=True),
        FilaParte(id=None, titulo="Añadida", nivel="doctorado"),
    ]


def test_el_id_de_una_parte_ajena_nunca_llega_a_las_filas() -> None:
    """Django lo trata como una parte nueva de este problema: la ajena no se toca."""
    problema = crear_problema(crear_autor())
    ajena = crear_parte(crear_problema(crear_autor("otra@ejemplo.cu")), titulo="Ajena")
    formulario = formulario_de_partes(
        problema,
        datos_partes(
            {"id": ajena.pk, "problema": problema.pk, "titulo": "Robada", "nivel": "maestria"},
            iniciales=1,
        ),
    )
    assert formulario.is_valid(), formulario.errors
    assert filas_de(formulario) == [FilaParte(id=None, titulo="Robada", nivel="maestria")]
