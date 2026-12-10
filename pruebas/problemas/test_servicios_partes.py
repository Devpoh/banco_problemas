"""Crear, corregir y borrar partes: el borrado protege las que ya tienen tesis."""

from dataclasses import FrozenInstanceError

import pytest

from banco.problemas.flujo import (
    ERROR_BORRAR_CON_SOLICITUDES,
    ERROR_BORRAR_PARTE,
    TransicionInvalida,
)
from banco.problemas.models import Parte
from banco.problemas.servicios_partes import ERROR_PARTE_AJENA, FilaParte, aplicar, niveles_de
from banco.problemas.validadores import DatoInvalido
from pruebas.problemas.ayudas import crear_autor, crear_parte, crear_problema, crear_solicitud

pytestmark = pytest.mark.django_db


def test_una_fila_sin_id_crea_una_parte_libre_del_problema() -> None:
    problema = crear_problema(crear_autor())
    aplicar(problema, [FilaParte(id=None, titulo="Nueva", descripcion="Algo", nivel="pregrado")])
    parte = problema.partes.get()
    assert (parte.titulo, parte.descripcion, parte.nivel, parte.estado) == (
        "Nueva",
        "Algo",
        "pregrado",
        "libre",
    )


def test_una_fila_leida_del_formulario_no_se_puede_cambiar() -> None:
    fila = FilaParte(id=None, titulo="Escrita")
    with pytest.raises(FrozenInstanceError):
        fila.titulo = "Otra"  # type: ignore[misc]


def test_una_fila_con_id_corrige_la_parte() -> None:
    problema = crear_problema(crear_autor())
    parte = crear_parte(problema, titulo="Vieja", nivel="pregrado")
    aplicar(problema, [FilaParte(id=parte.pk, titulo="Nueva", descripcion="D", nivel="doctorado")])
    parte.refresh_from_db()
    assert (parte.titulo, parte.descripcion, parte.nivel) == ("Nueva", "D", "doctorado")


def test_corregir_una_parte_no_cambia_su_estado() -> None:
    problema = crear_problema(crear_autor())
    parte = crear_parte(problema, estado="en_desarrollo")
    aplicar(problema, [FilaParte(id=parte.pk, titulo="Otro título", nivel="maestria")])
    parte.refresh_from_db()
    assert parte.estado == "en_desarrollo"


def test_una_parte_libre_se_borra() -> None:
    problema = crear_problema(crear_autor())
    parte = crear_parte(problema)
    aplicar(problema, [FilaParte(id=parte.pk, borrar=True)])
    assert not Parte.objects.filter(pk=parte.pk).exists()


@pytest.mark.parametrize("estado", ["en_desarrollo", "resuelta"])
def test_una_parte_con_tesis_no_se_borra(estado: str) -> None:
    problema = crear_problema(crear_autor())
    parte = crear_parte(problema, titulo="Con tesis", estado=estado)
    with pytest.raises(TransicionInvalida) as error:
        aplicar(problema, [FilaParte(id=parte.pk, borrar=True)])
    etiqueta = estado.replace("_", " ")
    assert str(error.value) == ERROR_BORRAR_PARTE.format(titulo="Con tesis", estado=etiqueta)
    assert Parte.objects.filter(pk=parte.pk).exists()


@pytest.mark.parametrize("estado", ["pendiente", "rechazada"])
def test_una_parte_libre_con_solicitudes_no_se_borra(estado: str) -> None:
    problema = crear_problema(crear_autor())
    parte = crear_parte(problema, titulo="Pedida")
    crear_solicitud(parte, crear_autor("tesista@ejemplo.cu"), estado=estado)
    with pytest.raises(TransicionInvalida) as error:
        aplicar(problema, [FilaParte(id=parte.pk, borrar=True)])
    assert str(error.value) == ERROR_BORRAR_CON_SOLICITUDES.format(titulo="Pedida")
    assert Parte.objects.filter(pk=parte.pk).exists()


def test_una_fila_nueva_marcada_para_borrar_no_crea_nada() -> None:
    problema = crear_problema(crear_autor())
    aplicar(problema, [FilaParte(id=None, titulo="Fantasma", borrar=True)])
    assert not problema.partes.exists()


def test_el_id_de_una_parte_ajena_no_se_toca_y_se_rechaza() -> None:
    problema = crear_problema(crear_autor())
    ajena = crear_parte(crear_problema(crear_autor("otra@ejemplo.cu")), titulo="Ajena")
    for fila in (FilaParte(id=ajena.pk, titulo="Robada"), FilaParte(id=ajena.pk, borrar=True)):
        with pytest.raises(DatoInvalido) as error:
            aplicar(problema, [fila])
        assert str(error.value) == ERROR_PARTE_AJENA
    ajena.refresh_from_db()
    assert ajena.titulo == "Ajena"


def test_los_niveles_se_leen_de_la_base_aunque_haya_partes_precargadas() -> None:
    problema = crear_problema(crear_autor())
    crear_parte(problema, nivel="pregrado")
    crear_parte(problema, nivel="")
    assert sorted(niveles_de(problema)) == ["", "pregrado"]


def test_un_problema_sin_partes_no_tiene_niveles() -> None:
    assert niveles_de(crear_problema(crear_autor())) == []
