"""Solicitudes de tesis: quién pide, quién decide, qué queda anotado y qué avisos salen."""

from collections.abc import Callable
from typing import Any

import pytest
from django.core import mail
from django.core.exceptions import PermissionDenied
from django.http import Http404

from banco.cuentas.models import Usuario
from banco.problemas.flujo import (
    ERROR_PARTE_OCUPADA,
    ERROR_SOLICITAR_NO_PUBLICO,
    ERROR_SOLICITUD_DECIDIDA,
    TransicionInvalida,
)
from banco.problemas.models import MAX_NOMBRE, Parte, Problema, Solicitud
from banco.problemas.servicios_solicitudes import (
    ERROR_YA_SOLICITADA,
    aceptar,
    rechazar,
    solicitar,
)
from banco.problemas.validadores import ERROR_TITULO_TESIS, ERROR_TUTOR, DatoInvalido
from pruebas.problemas.ayudas import (
    asignado_en_estado,
    crear_admin,
    crear_autor,
    crear_institucion,
    crear_investigador,
    crear_parte,
    crear_solicitud,
    crear_tesista,
    en_estado,
)

pytestmark = pytest.mark.django_db
URL = "https://banco.ejemplo.cu/problemas/mis-propuestas/"
Capturar = Callable[..., Any]


def publicado() -> tuple[Problema, Parte]:
    """Un problema publicado y asignado, con su única parte libre."""
    problema = asignado_en_estado(crear_autor(), "disponible")
    return problema, problema.partes.get()


def pedir(parte: Parte, tesista: Usuario, **cambios: str) -> Solicitud:
    datos = {"titulo_tesis": "Mi tesis", "tutor": "Dra. Núñez", "segundo_nombre": ""}
    return solicitar(parte.pk, tesista, **{**datos, **cambios})


def pasos(problema: Problema) -> list[tuple[str, int, int | None, str]]:
    return [(e.tipo, e.actor_id, e.destinatario_id, e.detalle) for e in problema.eventos.all()]


# --- solicitar ---


def test_solicitar_crea_una_solicitud_pendiente_y_la_anota() -> None:
    problema, parte = publicado()
    tesista = crear_tesista()
    solicitud = pedir(parte, tesista, segundo_nombre="Luis Pérez")
    solicitud.refresh_from_db()
    assert (solicitud.parte, solicitud.solicitante, solicitud.estado) == (
        parte,
        tesista,
        "pendiente",
    )
    assert (solicitud.titulo_tesis, solicitud.tutor, solicitud.segundo_nombre) == (
        "Mi tesis",
        "Dra. Núñez",
        "Luis Pérez",
    )
    assert pasos(problema) == [("tesis_solicitada", tesista.pk, None, parte.titulo)]


def test_solicitar_guarda_los_textos_sin_espacios_sobrantes() -> None:
    _, parte = publicado()
    solicitud = pedir(parte, crear_tesista(), titulo_tesis=" Tesis ", tutor=" Dr. Ríos ")
    assert (solicitud.titulo_tesis, solicitud.tutor) == ("Tesis", "Dr. Ríos")


def test_solicitar_con_el_titulo_de_la_parte_muy_largo_no_rompe_el_historial() -> None:
    problema = asignado_en_estado(crear_autor(), "disponible")
    parte = crear_parte(problema, titulo="Ñ" * 250)
    tesista = crear_tesista()
    pedir(parte, tesista)
    assert [e.detalle for e in problema.eventos.all()] == ["Ñ" * MAX_NOMBRE]


def test_solicitar_no_avisa_a_nadie(django_capture_on_commit_callbacks: Capturar) -> None:
    _, parte = publicado()
    with django_capture_on_commit_callbacks(execute=True):
        pedir(parte, crear_tesista())
    assert mail.outbox == []


def test_sin_correo_verificado_no_solicita() -> None:
    _, parte = publicado()
    with pytest.raises(PermissionDenied):
        pedir(parte, crear_autor("sin-verificar@ejemplo.cu"))
    assert not Solicitud.objects.exists()


def test_solicitar_una_parte_que_no_existe_es_404() -> None:
    with pytest.raises(Http404):
        solicitar(0, crear_tesista(), "Tesis", "Tutor", "")


@pytest.mark.parametrize("estado", ["pendiente", "devuelta", "rechazada"])
def test_no_se_solicita_una_parte_de_un_problema_sin_publicar(estado: str) -> None:
    problema = en_estado(crear_autor(), estado)
    parte = crear_parte(problema)
    with pytest.raises(TransicionInvalida) as error:
        pedir(parte, crear_tesista())
    assert str(error.value) == ERROR_SOLICITAR_NO_PUBLICO
    assert not Solicitud.objects.exists()


@pytest.mark.parametrize(
    ("estado", "etiqueta"), [("en_desarrollo", "en desarrollo"), ("resuelta", "resuelta")]
)
def test_no_se_solicita_una_parte_ocupada(estado: str, etiqueta: str) -> None:
    problema = asignado_en_estado(crear_autor(), "disponible")
    parte = crear_parte(problema, titulo="Ocupada", estado=estado)
    with pytest.raises(TransicionInvalida) as error:
        pedir(parte, crear_tesista())
    assert str(error.value) == ERROR_PARTE_OCUPADA.format(titulo="Ocupada", estado=etiqueta)
    assert not Solicitud.objects.exists()


def test_el_tutor_es_obligatorio() -> None:
    _, parte = publicado()
    with pytest.raises(DatoInvalido) as error:
        pedir(parte, crear_tesista(), tutor="  ")
    assert str(error.value) == ERROR_TUTOR
    assert not Solicitud.objects.exists()


def test_el_titulo_de_la_tesis_es_obligatorio() -> None:
    _, parte = publicado()
    with pytest.raises(DatoInvalido) as error:
        pedir(parte, crear_tesista(), titulo_tesis="")
    assert str(error.value) == ERROR_TITULO_TESIS


def test_no_se_solicita_dos_veces_la_misma_parte_mientras_se_espera() -> None:
    problema, parte = publicado()
    tesista = crear_tesista()
    pedir(parte, tesista)
    with pytest.raises(DatoInvalido) as error:
        pedir(parte, tesista, titulo_tesis="Otra")
    assert str(error.value) == ERROR_YA_SOLICITADA
    assert Solicitud.objects.count() == 1
    assert len(pasos(problema)) == 1


def test_varias_personas_pueden_pedir_la_misma_parte() -> None:
    _, parte = publicado()
    pedir(parte, crear_tesista("uno@ejemplo.cu"))
    pedir(parte, crear_tesista("dos@ejemplo.cu"))
    assert parte.solicitudes.count() == 2


def test_quien_fue_rechazado_puede_volver_a_pedir_la_parte() -> None:
    _, parte = publicado()
    tesista = crear_tesista()
    crear_solicitud(parte, tesista, estado="rechazada")
    pedir(parte, tesista)
    assert parte.solicitudes.filter(estado="pendiente").count() == 1


# --- aceptar ---


def test_aceptar_ocupa_la_parte_y_la_anota_y_avisa(
    django_capture_on_commit_callbacks: Capturar,
) -> None:
    problema, parte = publicado()
    tesista = crear_tesista(first_name="Carla")
    solicitud = crear_solicitud(parte, tesista, segundo_nombre="Luis Pérez")
    revisor = problema.asignado
    assert revisor is not None
    with django_capture_on_commit_callbacks(execute=True):
        aceptar(solicitud.pk, revisor, URL)
    solicitud.refresh_from_db()
    parte.refresh_from_db()
    assert (solicitud.estado, parte.estado) == ("aceptada", "en_desarrollo")
    assert pasos(problema) == [
        ("tesis_aceptada", revisor.pk, tesista.pk, parte.titulo),
        ("seguimiento", revisor.pk, None, "En desarrollo"),
    ]
    # Quien pidió la parte y, por el cambio de estado, el autor del problema.
    assert [correo.to for correo in mail.outbox] == [[tesista.email], [problema.autor.email]]
    correo = mail.outbox[0]
    assert correo.subject == f"Aceptaron tu solicitud de tesis: {parte.titulo}"
    assert "Hola Carla" in correo.body
    assert "«Mi tesis»" in correo.body
    assert URL in correo.body
    assert revisor.email not in correo.body


def test_aceptar_rechaza_las_demas_solicitudes_de_esa_parte_y_las_avisa(
    django_capture_on_commit_callbacks: Capturar,
) -> None:
    problema, parte = publicado()
    elegida = crear_solicitud(parte, crear_tesista("elegida@ejemplo.cu"))
    otra = crear_solicitud(parte, crear_tesista("otra@ejemplo.cu"))
    ya_rechazada = crear_solicitud(parte, crear_tesista("vieja@ejemplo.cu"), estado="rechazada")
    revisor = problema.asignado
    assert revisor is not None
    with django_capture_on_commit_callbacks(execute=True):
        aceptar(elegida.pk, revisor, URL)
    for solicitud in (elegida, otra, ya_rechazada):
        solicitud.refresh_from_db()
    assert (elegida.estado, otra.estado, ya_rechazada.estado) == (
        "aceptada",
        "rechazada",
        "rechazada",
    )
    assert [paso[0] for paso in pasos(problema)] == [
        "tesis_aceptada",
        "seguimiento",
        "tesis_rechazada",
    ]
    assert pasos(problema)[2][2] == otra.solicitante_id
    destinatarios = sorted(correo.to[0] for correo in mail.outbox)
    # Las dos personas que pidieron la parte y el autor, por el cambio de estado.
    assert destinatarios == sorted(["elegida@ejemplo.cu", "otra@ejemplo.cu", problema.autor.email])
    rechazo = next(correo for correo in mail.outbox if correo.to == ["otra@ejemplo.cu"])
    assert rechazo.subject == f"No se aceptó tu solicitud de tesis: {parte.titulo}"
    assert "elegida@ejemplo.cu" not in rechazo.body


def test_aceptar_no_toca_las_solicitudes_de_otras_partes() -> None:
    problema, parte = publicado()
    otra_parte = crear_parte(problema, titulo="Otra parte")
    elegida = crear_solicitud(parte, crear_tesista("elegida@ejemplo.cu"))
    ajena = crear_solicitud(otra_parte, crear_tesista("ajena@ejemplo.cu"))
    assert problema.asignado is not None
    aceptar(elegida.pk, problema.asignado, URL)
    ajena.refresh_from_db()
    otra_parte.refresh_from_db()
    assert (ajena.estado, otra_parte.estado) == ("pendiente", "libre")


def test_aceptar_pasa_el_problema_a_en_desarrollo() -> None:
    problema, parte = publicado()
    solicitud = crear_solicitud(parte, crear_tesista())
    assert problema.asignado is not None
    aceptar(solicitud.pk, problema.asignado, URL)
    problema.refresh_from_db()
    assert problema.estado == "en_desarrollo"


def test_rechazar_no_mueve_el_estado_del_problema_ni_lo_anota() -> None:
    problema, parte = publicado()
    solicitud = crear_solicitud(parte, crear_tesista())
    antes = problema.actualizado
    assert problema.asignado is not None
    rechazar(solicitud.pk, problema.asignado, URL)
    problema.refresh_from_db()
    assert (problema.estado, problema.actualizado) == ("disponible", antes)
    assert [e.tipo for e in problema.eventos.all()] == ["tesis_rechazada"]


def test_el_admin_decide_aunque_no_sea_el_asignado() -> None:
    _, parte = publicado()
    solicitud = crear_solicitud(parte, crear_tesista())
    assert aceptar(solicitud.pk, crear_admin(), URL).estado == "aceptada"


def test_el_admin_decide_un_publicado_sin_asignado() -> None:
    problema = en_estado(crear_autor(), "disponible")
    assert problema.asignado is None
    solicitud = crear_solicitud(problema.partes.get(), crear_tesista())
    assert aceptar(solicitud.pk, crear_admin(), URL).estado == "aceptada"


def decidir_sin_permiso(quien: Usuario, accion: Callable[..., Any]) -> None:
    _, parte = publicado()
    solicitud = crear_solicitud(parte, crear_tesista())
    with pytest.raises(PermissionDenied):
        accion(solicitud.pk, quien, URL)
    solicitud.refresh_from_db()
    parte.refresh_from_db()
    assert (solicitud.estado, parte.estado, parte.problema.eventos.count()) == (
        "pendiente",
        "libre",
        0,
    )


@pytest.mark.parametrize("accion", [aceptar, rechazar])
@pytest.mark.parametrize(
    "quien",
    [
        lambda: crear_autor("miembro@ejemplo.cu"),
        lambda: crear_investigador(crear_institucion("Otra universidad")),
        lambda: crear_tesista("solicitante-aparte@ejemplo.cu"),
    ],
    ids=["miembro", "investigador_de_otra_institucion", "tesista"],
)
def test_quien_no_revisa_el_problema_no_decide(
    quien: Callable[[], Usuario], accion: Callable[..., Any]
) -> None:
    decidir_sin_permiso(quien(), accion)


@pytest.mark.parametrize("accion", [aceptar, rechazar])
def test_un_investigador_de_la_institucion_sin_asignacion_no_decide(
    accion: Callable[..., Any],
) -> None:
    problema = en_estado(crear_autor(), "disponible")
    solicitud = crear_solicitud(problema.partes.get(), crear_tesista())
    with pytest.raises(PermissionDenied):
        accion(solicitud.pk, crear_investigador(problema.institucion), URL)
    solicitud.refresh_from_db()
    assert solicitud.estado == "pendiente"


@pytest.mark.parametrize("accion", [aceptar, rechazar])
def test_una_solicitud_decidida_no_se_decide_otra_vez(accion: Callable[..., Any]) -> None:
    problema, parte = publicado()
    solicitud = crear_solicitud(parte, crear_tesista(), estado="rechazada")
    assert problema.asignado is not None
    with pytest.raises(TransicionInvalida) as error:
        accion(solicitud.pk, problema.asignado, URL)
    assert str(error.value) == ERROR_SOLICITUD_DECIDIDA.format(estado="rechazada")
    assert problema.eventos.count() == 0


def test_no_se_acepta_una_solicitud_de_una_parte_que_ya_no_esta_libre() -> None:
    problema, parte = publicado()
    solicitud = crear_solicitud(parte, crear_tesista())
    parte.estado = "en_desarrollo"
    parte.save(update_fields=["estado"])
    assert problema.asignado is not None
    with pytest.raises(TransicionInvalida) as error:
        aceptar(solicitud.pk, problema.asignado, URL)
    assert str(error.value) == ERROR_PARTE_OCUPADA.format(
        titulo=parte.titulo, estado="en desarrollo"
    )
    solicitud.refresh_from_db()
    assert solicitud.estado == "pendiente"


@pytest.mark.parametrize("accion", [aceptar, rechazar])
def test_decidir_una_solicitud_que_no_existe_es_404(accion: Callable[..., Any]) -> None:
    with pytest.raises(Http404):
        accion(0, crear_admin(), URL)


# --- rechazar ---


def test_rechazar_deja_la_parte_libre_la_anota_y_avisa(
    django_capture_on_commit_callbacks: Capturar,
) -> None:
    problema, parte = publicado()
    tesista = crear_tesista()
    solicitud = crear_solicitud(parte, tesista)
    revisor = problema.asignado
    assert revisor is not None
    with django_capture_on_commit_callbacks(execute=True):
        rechazar(solicitud.pk, revisor, URL)
    solicitud.refresh_from_db()
    parte.refresh_from_db()
    assert (solicitud.estado, parte.estado) == ("rechazada", "libre")
    assert pasos(problema) == [("tesis_rechazada", revisor.pk, tesista.pk, parte.titulo)]
    assert [correo.to for correo in mail.outbox] == [[tesista.email]]
    assert mail.outbox[0].subject == f"No se aceptó tu solicitud de tesis: {parte.titulo}"


def test_rechazar_una_no_afecta_a_las_otras_pendientes() -> None:
    problema, parte = publicado()
    primera = crear_solicitud(parte, crear_tesista("uno@ejemplo.cu"))
    segunda = crear_solicitud(parte, crear_tesista("dos@ejemplo.cu"))
    assert problema.asignado is not None
    rechazar(primera.pk, problema.asignado, URL)
    segunda.refresh_from_db()
    assert segunda.estado == "pendiente"


def test_sin_nombre_completo_no_se_solicita_una_parte() -> None:
    parte = en_estado(crear_autor(), "disponible").partes.get()
    sin_apellidos = crear_tesista("vieja@ejemplo.cu", first_name="Ana")
    with pytest.raises(PermissionDenied):
        solicitar(parte.pk, sin_apellidos, "Mi tesis", "Dra. Pérez", "")
    assert not Solicitud.objects.exists()
