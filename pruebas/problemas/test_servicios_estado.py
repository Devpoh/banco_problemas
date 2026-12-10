"""El estado de lo publicado se calcula desde sus partes y cada cambio queda anotado."""

from collections.abc import Callable
from typing import Any

import pytest
from django.core import mail

from banco.cuentas.models import Usuario
from banco.problemas.flujo import ERROR_TEMATICA, TransicionInvalida
from banco.problemas.models import Parte, Problema
from banco.problemas.servicios_estado import recalcular
from banco.problemas.servicios_partes import FilaParte
from banco.problemas.servicios_revision import editar
from pruebas.problemas.ayudas import (
    asignado_en_estado,
    crear_autor,
    crear_investigador,
    crear_parte,
    crear_tematica,
    en_estado,
)

pytestmark = pytest.mark.django_db
URL = "https://banco.ejemplo.cu/problemas/mis-propuestas/"
Capturar = Callable[..., Any]


def con_partes(estado: str, *partes: str) -> Problema:
    """Un problema asignado en ese estado cuyas partes tienen los estados dados."""
    autor = crear_autor(f"autor{Problema.objects.count()}@ejemplo.cu")
    problema = asignado_en_estado(autor, estado)
    primera = problema.partes.get()
    Parte.objects.filter(pk=primera.pk).update(estado=partes[0])
    for numero, estado_parte in enumerate(partes[1:], start=2):
        crear_parte(problema, titulo=f"Parte {numero}", estado=estado_parte)
    return problema


def revisor(problema: Problema) -> Usuario:
    assert problema.asignado is not None
    return problema.asignado


def anotados(problema: Problema) -> list[tuple[str, str]]:
    return [(e.tipo, e.detalle) for e in problema.eventos.all()]


@pytest.mark.parametrize(
    ("origen", "partes", "esperado", "detalle"),
    [
        ("disponible", ("en_desarrollo",), "en_desarrollo", "En desarrollo"),
        ("disponible", ("libre", "resuelta"), "en_desarrollo", "En desarrollo"),
        ("en_desarrollo", ("libre", "libre"), "disponible", "Disponible"),
        ("en_desarrollo", ("resuelta", "resuelta"), "resuelto", "Resuelto"),
        ("resuelto", ("resuelta", "libre"), "en_desarrollo", "En desarrollo"),
    ],
)
def test_recalcular_pone_el_estado_que_piden_las_partes_y_lo_anota(
    origen: str, partes: tuple[str, ...], esperado: str, detalle: str
) -> None:
    problema = con_partes(origen, *partes)
    assert recalcular(problema, revisor(problema)) is True
    problema.refresh_from_db()
    assert problema.estado == esperado
    assert anotados(problema) == [("seguimiento", detalle)]
    assert problema.eventos.get().actor == revisor(problema)


def test_recalcular_sin_cambio_no_guarda_no_anota_y_no_avisa(
    django_capture_on_commit_callbacks: Capturar,
) -> None:
    problema = con_partes("en_desarrollo", "en_desarrollo", "libre")
    antes = problema.actualizado
    with django_capture_on_commit_callbacks(execute=True):
        assert recalcular(problema, revisor(problema), URL) is False
    problema.refresh_from_db()
    assert (problema.estado, problema.actualizado) == ("en_desarrollo", antes)
    assert anotados(problema) == []
    assert mail.outbox == []


def test_recalcular_avisa_al_autor_solo_si_se_pide_el_aviso(
    django_capture_on_commit_callbacks: Capturar,
) -> None:
    con_aviso = con_partes("disponible", "en_desarrollo")
    sin_aviso = con_partes("disponible", "en_desarrollo")
    with django_capture_on_commit_callbacks(execute=True):
        recalcular(sin_aviso, revisor(sin_aviso))
    assert mail.outbox == []
    with django_capture_on_commit_callbacks(execute=True):
        recalcular(con_aviso, revisor(con_aviso), URL)
    assert [correo.to for correo in mail.outbox] == [[con_aviso.autor.email]]


@pytest.mark.parametrize("estado", ["pendiente", "devuelta", "rechazada", "fusionada"])
def test_lo_no_publicado_no_se_toca_aunque_sus_partes_esten_ocupadas(estado: str) -> None:
    problema = en_estado(crear_autor(), estado)
    Parte.objects.filter(problema=problema).update(estado="en_desarrollo")
    assert recalcular(problema, crear_investigador()) is False
    problema.refresh_from_db()
    assert problema.estado == estado
    assert anotados(problema) == []


def test_un_publicado_sin_partes_conserva_su_estado() -> None:
    problema = asignado_en_estado(crear_autor(), "en_desarrollo")
    problema.partes.all().delete()
    assert recalcular(problema, revisor(problema)) is False
    problema.refresh_from_db()
    assert problema.estado == "en_desarrollo"


def test_si_falta_la_clasificacion_no_cambia_el_estado() -> None:
    problema = con_partes("disponible", "en_desarrollo")
    problema.tematicas.clear()
    with pytest.raises(TransicionInvalida) as error:
        recalcular(problema, revisor(problema))
    assert str(error.value) == ERROR_TEMATICA
    problema.refresh_from_db()
    assert problema.estado == "disponible"
    assert anotados(problema) == []


# --- editar las partes de lo publicado ---


def datos_edicion() -> dict[str, Any]:
    return {
        "titulo": "Título revisado",
        "descripcion": "Descripción revisada",
        "justificacion": "Impacto revisado",
        "palabras_clave": "revisión",
        "entidad_beneficiaria": "Ministerio",
        "proyecto": None,
        "tematicas": [crear_tematica()],
    }


def test_anadir_una_parte_libre_a_lo_resuelto_lo_deja_en_desarrollo(
    django_capture_on_commit_callbacks: Capturar,
) -> None:
    problema = con_partes("resuelto", "resuelta")
    nueva = FilaParte(id=None, titulo="Otra parte", nivel="maestria")
    with django_capture_on_commit_callbacks(execute=True):
        editar(problema.pk, revisor(problema), datos_edicion(), [nueva])
    problema.refresh_from_db()
    assert problema.estado == "en_desarrollo"
    assert anotados(problema) == [("seguimiento", "En desarrollo")]
    # El autor no ve las partes: editarlas no le manda correo.
    assert mail.outbox == []


def test_borrar_la_unica_parte_libre_de_un_problema_en_desarrollo_lo_deja_resuelto() -> None:
    problema = con_partes("en_desarrollo", "resuelta", "libre")
    libre = problema.partes.get(estado="libre")
    borrar = FilaParte(id=libre.pk, titulo=libre.titulo, borrar=True)
    editar(problema.pk, revisor(problema), datos_edicion(), [borrar])
    problema.refresh_from_db()
    assert problema.estado == "resuelto"
    assert problema.partes.count() == 1
    assert anotados(problema) == [("seguimiento", "Resuelto")]


def test_editar_sin_tocar_las_partes_no_cambia_el_estado_ni_lo_anota() -> None:
    problema = con_partes("en_desarrollo", "en_desarrollo")
    editar(problema.pk, revisor(problema), datos_edicion())
    problema.refresh_from_db()
    assert problema.estado == "en_desarrollo"
    assert anotados(problema) == []


def test_editar_una_pendiente_con_partes_nuevas_no_cambia_su_estado() -> None:
    problema = en_estado(crear_autor(), "pendiente", nivel="maestria")
    problema.asignado = crear_investigador(problema.institucion)
    problema.save(update_fields=["asignado"])
    nueva = FilaParte(id=None, titulo="Otra parte", nivel="doctorado")
    editar(problema.pk, revisor(problema), datos_edicion(), [nueva])
    problema.refresh_from_db()
    assert problema.estado == "pendiente"
    assert anotados(problema) == []
