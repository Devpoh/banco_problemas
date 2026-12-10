"""Documentos de apoyo en las pantallas: revisar, corregir y la ficha pública."""

from typing import Any

import pytest
from django.test import Client
from django.urls import reverse

from banco.cuentas.models import Usuario
from banco.problemas.flujo import Estado
from banco.problemas.models import Adjunto, Problema
from banco.problemas.validadores import ERROR_CANTIDAD, ERROR_CONTENIDO
from pruebas.problemas.ayudas import (
    asignado_en_estado,
    crear_asignado,
    crear_autor,
    crear_institucion,
    crear_investigador,
    crear_tematica,
    datos_de,
    datos_partes,
    pdf,
)

pytestmark = pytest.mark.django_db


def adjunto_de(problema: Problema, nombre: str, **campos: Any) -> Adjunto:
    return Adjunto.objects.create(
        problema=problema, archivo=pdf(nombre), nombre_original=nombre, **campos
    )


def envio(problema: Problema, **cambios: Any) -> dict[str, Any]:
    """El POST del formulario de revisión, con las partes que ya tiene el problema."""
    partes = [
        {"id": p.pk, "titulo": p.titulo, "descripcion": p.descripcion, "nivel": p.nivel}
        for p in problema.partes.all()
    ]
    return {
        "titulo": problema.titulo,
        "descripcion": problema.descripcion,
        "justificacion": problema.justificacion,
        "palabras_clave": problema.palabras_clave,
        "entidad_beneficiaria": problema.entidad_beneficiaria,
        "tematicas": [crear_tematica().pk],
        **datos_partes(*partes, iniciales=len(partes)),
        **cambios,
    }


def como(usuario: Usuario) -> Client:
    cliente = Client()
    cliente.force_login(usuario)
    return cliente


def url_revisar(problema: Problema) -> str:
    return reverse("revisar", args=[problema.pk])


def test_la_ficha_de_revision_deja_descargar_quitar_y_anadir() -> None:
    problema = crear_asignado(crear_autor())
    adjunto = adjunto_de(problema, "informe.pdf")
    html = como(problema.asignado).get(url_revisar(problema)).content.decode()
    assert 'enctype="multipart/form-data"' in html
    assert reverse("descargar_adjunto", args=[adjunto.pk]) in html
    assert f'name="quitar" value="{adjunto.pk}"' in html
    assert 'name="adjuntos"' in html


def test_lo_anadido_a_lo_publicado_se_ve_y_se_descarga_sin_cuenta_hasta_quitarlo() -> None:
    problema = asignado_en_estado(crear_autor(), Estado.DISPONIBLE.value)
    revisor = como(problema.asignado)
    respuesta = revisor.post(url_revisar(problema), envio(problema, adjuntos=[pdf("guía.pdf")]))
    assert respuesta.status_code == 302
    adjunto = problema.adjuntos.get()
    descarga = reverse("descargar_adjunto", args=[adjunto.pk])
    ficha = Client().get(reverse("detalle", args=[problema.pk])).content.decode()
    assert descarga in ficha and "guía.pdf" in ficha
    assert Client().get(descarga).status_code == 200

    respuesta = revisor.post(url_revisar(problema), envio(problema, quitar=[adjunto.pk]))
    assert respuesta.status_code == 302
    assert Client().get(descarga).status_code == 404


def test_guardar_y_aprobar_publica_con_el_documento() -> None:
    problema = crear_asignado(crear_autor(), nivel="maestria")
    datos = envio(problema, adjuntos=[pdf()], aprobar="1")
    assert como(problema.asignado).post(url_revisar(problema), datos).status_code == 302
    problema.refresh_from_db()
    assert problema.estado == Estado.DISPONIBLE
    assert problema.adjuntos.get().de_revision is True


@pytest.mark.parametrize(
    ("archivos", "error"),
    [
        ([("falso.pdf", b"MZ no es un PDF")], ERROR_CONTENIDO),
        ([("a.pdf", None), ("b.pdf", None), ("c.pdf", None), ("d.pdf", None)], ERROR_CANTIDAD),
    ],
)
def test_un_archivo_que_no_cumple_se_explica_junto_al_campo(
    archivos: list[tuple[str, bytes | None]], error: str
) -> None:
    problema = crear_asignado(crear_autor())
    subidos = [pdf(n) if c is None else pdf(n, c) for n, c in archivos]
    datos = envio(problema, adjuntos=subidos, titulo="Título cambiado")
    respuesta = como(problema.asignado).post(url_revisar(problema), datos)
    assert respuesta.status_code == 200
    assert respuesta.context["edicion"].errors["adjuntos"] == [error]
    problema.refresh_from_db()
    assert problema.titulo != "Título cambiado"
    assert not problema.adjuntos.exists()


def test_no_se_puede_quitar_el_documento_de_otro_problema() -> None:
    problema = crear_asignado(crear_autor())
    ajeno = adjunto_de(crear_asignado(crear_autor("otra@ejemplo.cu")), "ajeno.pdf")
    respuesta = como(problema.asignado).post(
        url_revisar(problema), envio(problema, quitar=[ajeno.pk])
    )
    assert respuesta.status_code == 200
    assert "quitar" in respuesta.context["edicion"].errors
    assert Adjunto.objects.filter(pk=ajeno.pk).exists()


@pytest.mark.parametrize(
    ("quien", "estado", "codigo"),
    [
        ("anonimo", "disponible", 302),
        ("miembro", "disponible", 403),
        ("sin_asignar", "disponible", 403),
        ("otra_institucion", "disponible", 403),
        ("sin_asignar", "pendiente", 404),
        ("otra_institucion", "pendiente", 404),
        ("miembro", "pendiente", 404),
    ],
)
def test_quien_no_revisa_no_adjunta(quien: str, estado: str, codigo: int) -> None:
    problema = asignado_en_estado(crear_autor(), estado)
    problema.asignado = None
    problema.save(update_fields=["asignado"])
    clientes = {
        "anonimo": Client,
        "miembro": lambda: como(crear_autor("miembro@ejemplo.cu")),
        "sin_asignar": lambda: como(crear_investigador(problema.institucion)),
        "otra_institucion": lambda: como(crear_investigador(crear_institucion("Otra"))),
    }
    respuesta = clientes[quien]().post(url_revisar(problema), envio(problema, adjuntos=[pdf()]))
    assert respuesta.status_code == codigo
    assert not problema.adjuntos.exists()


def test_al_corregir_lo_de_quien_revisa_se_ve_pero_no_se_puede_quitar() -> None:
    autor = crear_autor()
    problema = asignado_en_estado(autor, Estado.DEVUELTA.value)
    propio = adjunto_de(problema, "propio.pdf")
    del_revisor = adjunto_de(problema, "guía.pdf", de_revision=True)
    cliente = como(autor)
    url = reverse("corregir", args=[problema.pk])
    html = cliente.get(url).content.decode()
    assert f'name="quitar" value="{propio.pk}"' in html
    assert f'name="quitar" value="{del_revisor.pk}"' not in html
    assert "Quien revisa añadió" in html and "guía.pdf" in html

    datos = datos_de(institucion=problema.institucion.pk, proyecto="", quitar=[del_revisor.pk])
    respuesta = cliente.post(url, {**datos, **datos_partes()})
    assert respuesta.status_code == 200
    assert "quitar" in respuesta.context["formulario"].errors
    assert problema.adjuntos.count() == 2
