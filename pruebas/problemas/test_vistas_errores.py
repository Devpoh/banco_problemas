"""El aviso de arriba en proponer, corregir y revisar: cada enlace llega a un campo que existe."""

import re
from typing import Any

import pytest
from django.test import Client
from django.urls import reverse

from banco.cuentas.models import Usuario
from banco.problemas.flujo import Estado
from pruebas.problemas.ayudas import (
    asignado_en_estado,
    crear_admin,
    crear_autor,
    crear_institucion,
    crear_investigador,
    crear_problema,
    crear_tesista,
    datos_partes,
    pdf,
)

pytestmark = pytest.mark.django_db
AVISO = 'class="resumen-errores" role="alert" tabindex="-1" autofocus'
VOLVER_A_ELEGIR = "Vuelve a elegir los archivos"


def entrar(usuario: Usuario) -> Client:
    cliente = Client()
    cliente.force_login(usuario, backend="django.contrib.auth.backends.ModelBackend")
    return cliente


def anclas(respuesta: Any) -> list[str]:
    """Los destinos del aviso, tras comprobar que todos existen en la misma página."""
    html = respuesta.content.decode()
    assert AVISO in html
    aviso = html.split(AVISO, 1)[1].split("</div>", 1)[0]
    destinos = re.findall(r'href="#([^"]+)"', aviso)
    for destino in destinos:
        assert f'id="{destino}"' in html, destino
    return destinos


def propuesta(**cambios: Any) -> dict[str, Any]:
    datos = {
        "titulo": "Título",
        "descripcion": "Descripción",
        "justificacion": "Impacto",
        "palabras_clave": "datos",
        "entidad_beneficiaria": "UCI",
        "institucion": crear_institucion().pk,
        **datos_partes(),
    }
    return {**datos, **cambios}


def test_sin_errores_no_hay_aviso() -> None:
    respuesta = entrar(crear_tesista()).get(reverse("proponer"))

    assert "resumen-errores" not in respuesta.content.decode()


def test_proponer_enlaza_cada_campo_y_cada_parte_con_error() -> None:
    datos = propuesta(titulo="", **datos_partes({"descripcion": "sin título"}))

    respuesta = entrar(crear_tesista()).post(reverse("proponer"), datos)

    assert anclas(respuesta) == ["id_titulo", "id_partes-0-titulo"]
    assert VOLVER_A_ELEGIR not in respuesta.content.decode()


def test_si_habia_archivos_avisa_de_que_hay_que_volver_a_elegirlos() -> None:
    datos = propuesta(titulo="", adjuntos=pdf())

    respuesta = entrar(crear_tesista()).post(reverse("proponer"), datos)

    assert VOLVER_A_ELEGIR in respuesta.content.decode()


def test_corregir_tambien_avisa_arriba() -> None:
    autor = crear_autor()
    problema = crear_problema(autor, estado=Estado.DEVUELTA.value, motivo="Falta contexto")

    respuesta = entrar(autor).post(reverse("corregir", args=[problema.pk]), propuesta(titulo=""))

    assert anclas(respuesta) == ["id_titulo"]


def pendiente() -> tuple[Client, Any]:
    problema = asignado_en_estado(crear_autor(), Estado.PENDIENTE.value)
    asignado_en_estado(crear_autor("otra@ejemplo.cu"), Estado.PENDIENTE.value)
    return entrar(crear_investigador(problema.institucion)), problema


def test_revisar_enlaza_los_errores_de_la_ficha_y_de_sus_partes() -> None:
    cliente, problema = pendiente()
    datos = propuesta(titulo="", **datos_partes({"descripcion": "sin título"}))

    respuesta = cliente.post(reverse("revisar", args=[problema.pk]), datos)

    assert anclas(respuesta) == ["id_titulo", "id_partes-0-titulo"]


@pytest.mark.parametrize(
    ("nombre", "esperadas"),
    [
        ("devolver", ["id_devolver-motivo"]),
        ("rechazar", ["id_rechazar-motivo", "id_rechazar-confirmar"]),
        ("fusionar", ["id_fusion-principal", "id_fusion-confirmar"]),
    ],
)
def test_cada_decision_incompleta_se_avisa_arriba(nombre: str, esperadas: list[str]) -> None:
    cliente, problema = pendiente()

    respuesta = cliente.post(reverse(nombre, args=[problema.pk]), {})

    assert anclas(respuesta) == esperadas


def test_fusionar_sin_otra_propuesta_avisa_sin_enlaces_rotos() -> None:
    problema = asignado_en_estado(crear_autor(), Estado.PENDIENTE.value)

    cliente = entrar(crear_investigador(problema.institucion))
    respuesta = cliente.post(reverse("fusionar", args=[problema.pk]), {})

    assert anclas(respuesta) == []
    assert "Fusionar. Propuesta principal: Este campo es obligatorio." in respuesta.content.decode()


def test_asignar_sin_elegir_a_nadie_se_avisa_arriba() -> None:
    problema = crear_problema(crear_autor())

    respuesta = entrar(crear_admin()).post(reverse("asignar", args=[problema.pk]), {})

    assert anclas(respuesta) == ["id_destinatario"]


def test_liberar_sin_confirmar_lo_dice_sin_doble_puntuacion() -> None:
    problema = asignado_en_estado(crear_autor(), Estado.DISPONIBLE.value)
    parte = problema.partes.get()
    cliente = entrar(crear_investigador(problema.institucion))

    respuesta = cliente.post(reverse("liberar_parte", args=[parte.pk]), follow=True)

    assert [str(mensaje) for mensaje in respuesta.context["messages"]] == [
        "Confirmo que esta tesis ya no se está haciendo: Este campo es obligatorio."
    ]
