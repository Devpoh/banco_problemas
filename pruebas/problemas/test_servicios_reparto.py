"""Reparto: quién asigna, a quién, qué queda anotado y qué avisos salen."""

from collections.abc import Callable
from typing import Any

import pytest
from django.core import mail
from django.core.exceptions import PermissionDenied
from django.http import Http404

from banco.problemas import servicios, servicios_revision
from banco.problemas.flujo import Estado, TransicionInvalida
from banco.problemas.models import Evento, Problema
from banco.problemas.servicios_partes import FilaParte
from banco.problemas.servicios_reparto import ERROR_DESTINATARIO, ERROR_PROPIA, asignar
from banco.problemas.validadores import DatoInvalido
from pruebas.problemas.ayudas import (
    asignado_en_estado,
    crear_admin,
    crear_asignado,
    crear_autor,
    crear_institucion,
    crear_investigador,
    crear_problema,
    crear_tematica,
    datos_de,
    en_estado,
)

pytestmark = pytest.mark.django_db
URL = "https://banco.ejemplo.cu/revision/1/"


def pasos(problema: Problema) -> list[tuple[str, int, int | None]]:
    return [(e.tipo, e.actor_id, e.destinatario_id) for e in problema.eventos.all()]


def test_asignar_guarda_anota_y_avisa_a_quien_revisa(
    django_capture_on_commit_callbacks: Callable[..., Any],
) -> None:
    autor = crear_autor("autora-secreta@ejemplo.cu", first_name="Berta")
    problema = crear_problema(autor, anonimo=True, titulo="Radar\ncostero")
    admin, investigador = crear_admin(), crear_investigador()
    with django_capture_on_commit_callbacks(execute=True):
        asignar(problema.pk, admin, investigador.pk, URL)
    problema.refresh_from_db()
    assert problema.asignado == investigador
    assert pasos(problema) == [("asignada", admin.pk, investigador.pk)]
    assert [correo.to for correo in mail.outbox] == [[investigador.email]]
    assert mail.outbox[0].subject == "Tienes una propuesta por revisar: Radar costero"
    assert URL in mail.outbox[0].body
    assert "Berta" not in mail.outbox[0].body
    assert autor.email not in mail.outbox[0].body


def test_asignar_no_cuenta_como_novedad_del_catalogo() -> None:
    problema = en_estado(crear_autor(), "disponible")
    antes = problema.actualizado
    asignar(problema.pk, crear_admin(), crear_investigador().pk, URL)
    problema.refresh_from_db()
    assert problema.actualizado == antes
    assert problema.asignado is not None


def test_repetir_la_misma_asignacion_no_anota_ni_avisa(
    django_capture_on_commit_callbacks: Callable[..., Any],
) -> None:
    problema = crear_asignado(crear_autor())
    with django_capture_on_commit_callbacks(execute=True):
        asignar(problema.pk, crear_admin(), crear_investigador().pk, URL)
    assert pasos(problema) == []
    assert mail.outbox == []


def test_reasignar_deja_el_historial_de_las_dos() -> None:
    problema = crear_problema(crear_autor())
    admin, investigador = crear_admin(), crear_investigador()
    asignar(problema.pk, admin, investigador.pk, URL)
    asignar(problema.pk, admin, admin.pk, URL)
    assert pasos(problema) == [
        ("asignada", admin.pk, investigador.pk),
        ("asignada", admin.pk, admin.pk),
    ]


def test_solo_el_admin_reparte() -> None:
    problema = crear_asignado(crear_autor())
    investigador = crear_investigador()
    with pytest.raises(PermissionDenied):
        asignar(problema.pk, investigador, crear_admin().pk, URL)
    problema.refresh_from_db()
    assert problema.asignado == investigador
    assert pasos(problema) == []


def test_asignar_algo_que_no_existe_es_404() -> None:
    with pytest.raises(Http404):
        asignar(999_999, crear_admin(), crear_investigador().pk, URL)


@pytest.mark.parametrize("estado", ["rechazada", "fusionada"])
def test_lo_cerrado_no_se_asigna(estado: str) -> None:
    problema = en_estado(crear_autor(), estado)
    with pytest.raises(TransicionInvalida):
        asignar(problema.pk, crear_admin(), crear_investigador().pk, URL)
    assert pasos(problema) == []


def test_no_se_asigna_a_quien_no_puede_revisarla() -> None:
    problema = crear_problema(crear_autor())
    ajeno = crear_investigador(crear_institucion("Otra universidad"))
    for destinatario_id in (ajeno.pk, crear_autor("m@ejemplo.cu").pk, 999_999):
        with pytest.raises(DatoInvalido, match=ERROR_DESTINATARIO):
            asignar(problema.pk, crear_admin(), destinatario_id, URL)
    problema.refresh_from_db()
    assert problema.asignado is None


def test_asignar_la_propia_propuesta_pide_confirmarlo() -> None:
    investigador = crear_investigador()
    problema = crear_problema(investigador)
    admin = crear_admin()
    with pytest.raises(DatoInvalido, match=ERROR_PROPIA):
        asignar(problema.pk, admin, investigador.pk, URL)
    assert pasos(problema) == []
    asignar(problema.pk, admin, investigador.pk, URL, confirmada_propia=True)
    assert pasos(problema) == [("asignada", admin.pk, investigador.pk)]


def corregir(problema: Problema, **cambios: Any) -> None:
    datos = datos_de(**cambios)
    servicios.corregir(problema.pk, problema.autor, datos, [], [], URL)


def test_corregir_vuelve_a_quien_la_tenia() -> None:
    problema = asignado_en_estado(crear_autor(), "devuelta")
    corregir(problema)
    problema.refresh_from_db()
    assert problema.asignado == crear_investigador()
    assert pasos(problema) == [("corregida", problema.autor_id, None)]


def test_corregir_cambiando_de_institucion_la_deja_sin_asignar() -> None:
    problema = asignado_en_estado(crear_autor(), "devuelta")
    corregir(problema, institucion=crear_institucion("Otra universidad"))
    problema.refresh_from_db()
    assert problema.asignado is None
    assert [tipo for tipo, _, _ in pasos(problema)] == ["corregida", "sin_asignar"]


def test_si_la_tiene_un_admin_cambiar_de_institucion_no_la_quita() -> None:
    problema = en_estado(crear_autor(), "devuelta", asignado=crear_admin())
    corregir(problema, institucion=crear_institucion("Otra universidad"))
    problema.refresh_from_db()
    assert problema.asignado == crear_admin()


def datos_revision() -> dict[str, Any]:
    return {**datos_de(), "tematicas": [crear_tematica()]}


@pytest.mark.parametrize(
    ("decidir", "tipo"),
    [
        (lambda p, r: servicios_revision.devolver(p.pk, r, "Falta", URL), Evento.Tipo.DEVUELTA),
        (lambda p, r: servicios_revision.rechazar(p.pk, r, "Falta", URL), Evento.Tipo.RECHAZADA),
        (
            lambda p, r: servicios_revision.editar_y_aprobar(
                p.pk, r, datos_revision(), URL, [FilaParte(id=None, titulo="P", nivel="maestria")]
            ),
            Evento.Tipo.APROBADA,
        ),
    ],
)
def test_cada_decision_queda_en_el_historial(
    decidir: Callable[..., Any], tipo: Evento.Tipo
) -> None:
    problema = crear_asignado(crear_autor())
    decidir(problema, crear_investigador())
    assert pasos(problema) == [(tipo, crear_investigador().pk, None)]


def test_fusionar_y_el_seguimiento_tambien_quedan_anotados() -> None:
    investigador = crear_investigador()
    problema = crear_asignado(crear_autor())
    publicada = en_estado(crear_autor("b@ejemplo.cu"), "disponible")
    servicios_revision.fusionar(problema.pk, publicada.pk, investigador, URL)
    assert pasos(problema) == [("fusionada", investigador.pk, None)]
    otra = asignado_en_estado(crear_autor("c@ejemplo.cu"), "disponible")
    servicios_revision.cambiar_seguimiento(otra.pk, investigador, Estado.EN_DESARROLLO, URL)
    assert [(e.tipo, e.detalle) for e in otra.eventos.all()] == [("seguimiento", "En desarrollo")]


def test_una_decision_que_falla_no_deja_rastro() -> None:
    problema = crear_asignado(crear_autor())
    with pytest.raises(TransicionInvalida):
        servicios_revision.aprobar(problema.pk, crear_investigador(), URL)
    assert pasos(problema) == []
