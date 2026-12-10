"""Documentos de quien revisa: quién, en qué estados, con qué reglas y qué queda anotado."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from django.core.exceptions import PermissionDenied

from banco.cuentas.models import Usuario
from banco.problemas import servicios_revision as revision
from banco.problemas.flujo import Estado, TransicionInvalida
from banco.problemas.models import MAX_NOMBRE, Adjunto, Evento, Problema
from banco.problemas.validadores import ERROR_CANTIDAD, ERROR_CONTENIDO, DatoInvalido
from pruebas.problemas.ayudas import (
    PDF,
    asignado_en_estado,
    crear_admin,
    crear_asignado,
    crear_autor,
    crear_investigador,
    crear_tematica,
    pdf,
)

pytestmark = pytest.mark.django_db
URL = "https://banco.ejemplo.cu/problemas/mis-propuestas/"
ABIERTOS = ("pendiente", "disponible", "en_desarrollo", "resuelto")
CERRADOS = ("devuelta", "rechazada", "fusionada")
# El estado de lo publicado sale de sus partes: sin esto el montaje sería imposible.
PARTE_DE = {"en_desarrollo": "en_desarrollo", "resuelto": "resuelta"}


def datos_revision(**cambios: Any) -> dict[str, Any]:
    datos: dict[str, Any] = {
        "titulo": "Título revisado",
        "descripcion": "Descripción",
        "justificacion": "Impacto",
        "palabras_clave": "datos",
        "entidad_beneficiaria": "UCI",
        "proyecto": None,
        "tematicas": [crear_tematica()],
    }
    return {**datos, **cambios}


def editar(problema: Problema, revisor: Usuario, *, subir: Any = (), quitar: Any = ()) -> None:
    revision.editar(
        problema.pk, revisor, datos_revision(), archivos=list(subir), quitar_ids=list(quitar)
    )


def con_adjunto(problema: Problema, nombre: str = "del-autor.pdf") -> Adjunto:
    return Adjunto.objects.create(problema=problema, archivo=pdf(nombre), nombre_original=nombre)


def en_disco(carpeta: Path) -> list[Path]:
    return [ruta for ruta in carpeta.rglob("*") if ruta.is_file()]


def historial(problema: Problema) -> list[tuple[str, str]]:
    tipos = (Evento.Tipo.ADJUNTO_SUBIDO, Evento.Tipo.ADJUNTO_QUITADO)
    return [(e.tipo, e.detalle) for e in problema.eventos.filter(tipo__in=tipos)]


@pytest.mark.parametrize("estado", ABIERTOS)
def test_el_asignado_adjunta_a_lo_pendiente_y_a_lo_publicado(estado: str) -> None:
    problema = asignado_en_estado(crear_autor(), estado)
    problema.partes.update(estado=PARTE_DE.get(estado, "libre"))
    editar(problema, problema.asignado, subir=[pdf("guía.pdf")])
    problema.refresh_from_db()
    assert problema.estado == estado
    adjunto = problema.adjuntos.get()
    assert (adjunto.nombre_original, adjunto.de_revision) == ("guía.pdf", True)
    assert adjunto.archivo.open("rb").read() == PDF
    assert historial(problema) == [("adjunto_subido", "guía.pdf")]
    assert problema.eventos.get(tipo="adjunto_subido").actor == problema.asignado


def test_el_admin_adjunta_aunque_no_lo_tenga_asignado() -> None:
    problema = asignado_en_estado(crear_autor(), Estado.DISPONIBLE.value)
    editar(problema, crear_admin(), subir=[pdf()])
    assert problema.adjuntos.count() == 1


def test_aprobar_publica_con_los_documentos_nuevos() -> None:
    problema = crear_asignado(crear_autor(), nivel="maestria")
    revision.editar_y_aprobar(
        problema.pk, problema.asignado, datos_revision(), URL, archivos=[pdf()]
    )
    problema.refresh_from_db()
    assert problema.estado == Estado.DISPONIBLE
    assert problema.adjuntos.get().de_revision is True


def test_quitar_borra_la_fila_y_el_archivo_solo_al_confirmar(
    media_temporal: Path, django_capture_on_commit_callbacks: Callable[..., Any]
) -> None:
    problema = crear_asignado(crear_autor())
    del_autor = con_adjunto(problema)
    queda = con_adjunto(problema, "queda.pdf")
    ruta = media_temporal / del_autor.archivo.name
    with django_capture_on_commit_callbacks(execute=False) as pendientes:
        editar(problema, problema.asignado, quitar=[del_autor.pk])
    assert ruta.exists()
    assert list(problema.adjuntos.all()) == [queda]
    assert historial(problema) == [("adjunto_quitado", "del-autor.pdf")]
    for confirmar in pendientes:
        confirmar()
    assert not ruta.exists()


def test_quitar_ignora_un_documento_de_otro_problema() -> None:
    problema = crear_asignado(crear_autor())
    ajeno = con_adjunto(crear_asignado(crear_autor("otra@ejemplo.cu")))
    editar(problema, problema.asignado, quitar=[ajeno.pk])
    assert Adjunto.objects.filter(pk=ajeno.pk).exists()
    assert historial(problema) == []


def test_el_limite_es_comun_y_cuenta_lo_que_se_quita() -> None:
    problema = crear_asignado(crear_autor())
    primero = con_adjunto(problema)
    con_adjunto(problema)
    con_adjunto(problema)
    with pytest.raises(DatoInvalido) as error:
        editar(problema, problema.asignado, subir=[pdf()])
    assert str(error.value) == ERROR_CANTIDAD
    editar(problema, problema.asignado, subir=[pdf("nuevo.pdf")], quitar=[primero.pk])
    assert problema.adjuntos.count() == 3


def test_un_contenido_falso_no_guarda_nada_ni_la_edicion(media_temporal: Path) -> None:
    problema = crear_asignado(crear_autor())
    falso = pdf("falso.pdf", b"MZ\x90\x00 no es un PDF")
    with pytest.raises(DatoInvalido) as error:
        editar(problema, problema.asignado, subir=[pdf(), falso])
    assert str(error.value) == ERROR_CONTENIDO
    problema.refresh_from_db()
    assert problema.titulo != "Título revisado"
    assert not problema.adjuntos.exists()
    assert en_disco(media_temporal) == []


def test_si_no_se_puede_aprobar_no_queda_ningun_archivo(media_temporal: Path) -> None:
    sin_partes = crear_asignado(crear_autor())
    with pytest.raises(TransicionInvalida):
        revision.editar_y_aprobar(
            sin_partes.pk, sin_partes.asignado, datos_revision(), URL, archivos=[pdf()]
        )
    assert en_disco(media_temporal) == []


def test_un_nombre_larguisimo_se_recorta_en_el_historial() -> None:
    problema = crear_asignado(crear_autor())
    nombre = "n" * 200 + ".pdf"
    editar(problema, problema.asignado, subir=[pdf(nombre)])
    assert problema.adjuntos.get().nombre_original == nombre
    assert historial(problema) == [("adjunto_subido", nombre[:MAX_NOMBRE])]


def test_un_investigador_no_asignado_no_adjunta_ni_quita(media_temporal: Path) -> None:
    investigador = crear_investigador()
    problema = asignado_en_estado(crear_autor(), Estado.DISPONIBLE.value)
    problema.asignado = None
    problema.save(update_fields=["asignado"])
    adjunto = con_adjunto(problema)
    with pytest.raises(PermissionDenied):
        editar(problema, investigador, subir=[pdf()], quitar=[adjunto.pk])
    assert list(problema.adjuntos.all()) == [adjunto]
    assert len(en_disco(media_temporal)) == 1


@pytest.mark.parametrize("estado", CERRADOS)
def test_lo_devuelto_o_cerrado_no_admite_cambios_de_documentos(estado: str) -> None:
    problema = asignado_en_estado(crear_autor(), estado)
    adjunto = con_adjunto(problema)
    with pytest.raises(TransicionInvalida):
        editar(problema, problema.asignado, subir=[pdf()], quitar=[adjunto.pk])
    assert list(problema.adjuntos.all()) == [adjunto]
