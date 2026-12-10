"""Liberar y resolver una parte: quién puede, qué queda anotado y cómo se mueve el estado."""

from collections.abc import Callable
from typing import Any

import pytest
from django.core import mail
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.http import Http404
from django.utils import timezone

from banco.cuentas.models import Usuario
from banco.problemas.flujo import (
    ERROR_NO_EN_DESARROLLO,
    ERROR_RESOLVER_NO_PUBLICO,
    TransicionInvalida,
)
from banco.problemas.models import Parte, Problema, Solicitud
from banco.problemas.servicios_resolucion import liberar, resolver
from banco.problemas.servicios_solicitudes import aceptar
from banco.problemas.validadores import ERROR_REFERENCIA, DatoInvalido
from pruebas.problemas.ayudas import (
    asignado_en_estado,
    crear_admin,
    crear_autor,
    crear_institucion,
    crear_investigador,
    crear_parte,
    crear_solicitud,
    crear_tesista,
)

pytestmark = pytest.mark.django_db
URL = "https://banco.ejemplo.cu/problemas/mis-propuestas/"
REFERENCIA = "https://repositorio.ejemplo.cu/tesis/42"
Capturar = Callable[..., Any]


def revisor_de(problema: Problema) -> Usuario:
    assert problema.asignado is not None
    return problema.asignado


def con_tesis() -> tuple[Problema, Parte, Solicitud]:
    """Un problema con una sola parte, ocupada por una tesis aceptada."""
    problema = asignado_en_estado(crear_autor(), "disponible")
    parte = problema.partes.get()
    solicitud = crear_solicitud(parte, crear_tesista())
    aceptar(solicitud.pk, revisor_de(problema), URL)
    problema.refresh_from_db()
    parte.refresh_from_db()
    solicitud.refresh_from_db()
    assert (problema.estado, parte.estado, solicitud.estado) == (
        "en_desarrollo",
        "en_desarrollo",
        "aceptada",
    )
    return problema, parte, solicitud


def pasos(problema: Problema) -> list[tuple[str, int, int | None, str]]:
    return [(e.tipo, e.actor_id, e.destinatario_id, e.detalle) for e in problema.eventos.all()]


# --- liberar ---


def test_liberar_deja_la_parte_libre_suelta_la_tesis_y_devuelve_el_problema_a_disponible() -> None:
    problema, parte, solicitud = con_tesis()
    liberar(parte.pk, revisor_de(problema), URL)
    for objeto in (problema, parte, solicitud):
        objeto.refresh_from_db()
    assert (problema.estado, parte.estado, solicitud.estado) == ("disponible", "libre", "liberada")


def test_liberar_anota_la_causa_antes_del_cambio_de_estado_y_nombra_a_la_persona() -> None:
    problema, parte, solicitud = con_tesis()
    revisor = revisor_de(problema)
    antes = problema.eventos.count()
    liberar(parte.pk, revisor, URL)
    assert pasos(problema)[antes:] == [
        ("parte_liberada", revisor.pk, solicitud.solicitante_id, parte.titulo),
        ("seguimiento", revisor.pk, None, "Disponible"),
    ]


def test_liberar_una_parte_deja_que_otra_persona_pida_y_obtenga_la_tesis() -> None:
    problema, parte, _ = con_tesis()
    liberar(parte.pk, revisor_de(problema), URL)
    otra = crear_solicitud(parte, crear_tesista("otra@ejemplo.cu"))
    aceptar(otra.pk, revisor_de(problema), URL)
    otra.refresh_from_db()
    parte.refresh_from_db()
    assert (otra.estado, parte.estado) == ("aceptada", "en_desarrollo")


def test_liberar_por_segunda_vez_suelta_la_tesis_vigente_y_no_la_ya_liberada() -> None:
    problema, parte, primera = con_tesis()
    liberar(parte.pk, revisor_de(problema), URL)
    segunda = crear_solicitud(parte, crear_tesista("otra@ejemplo.cu"))
    aceptar(segunda.pk, revisor_de(problema), URL)
    liberar(parte.pk, revisor_de(problema), URL)
    primera.refresh_from_db()
    segunda.refresh_from_db()
    assert (primera.estado, segunda.estado) == ("liberada", "liberada")
    liberaciones = [paso[2] for paso in pasos(problema) if paso[0] == "parte_liberada"]
    assert liberaciones == [primera.solicitante_id, segunda.solicitante_id]


def test_liberar_con_otra_parte_en_curso_mantiene_el_problema_en_desarrollo() -> None:
    problema, parte, _ = con_tesis()
    otra_parte = crear_parte(problema, titulo="Otra parte", estado="en_desarrollo")
    liberar(parte.pk, revisor_de(problema), URL)
    problema.refresh_from_db()
    otra_parte.refresh_from_db()
    assert (problema.estado, otra_parte.estado) == ("en_desarrollo", "en_desarrollo")
    assert [paso[0] for paso in pasos(problema)].count("seguimiento") == 1


def test_liberar_una_parte_heredada_sin_solicitud_funciona() -> None:
    problema = asignado_en_estado(crear_autor(), "en_desarrollo")
    parte = problema.partes.get()
    parte.estado = "en_desarrollo"
    parte.save(update_fields=["estado"])
    liberar(parte.pk, revisor_de(problema), URL)
    parte.refresh_from_db()
    assert parte.estado == "libre"
    assert pasos(problema)[0][2] is None


def test_liberar_avisa_solo_del_cambio_de_estado_al_autor(
    django_capture_on_commit_callbacks: Capturar,
) -> None:
    problema, parte, solicitud = con_tesis()
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        liberar(parte.pk, revisor_de(problema), URL)
    # No hay aviso a quien perdió la parte: el plan no lo pide (decisión provisional).
    assert [correo.to for correo in mail.outbox] == [[problema.autor.email]]
    assert solicitud.solicitante.email not in mail.outbox[0].to


# --- resolver ---


def test_resolver_guarda_la_constancia_y_pasa_el_problema_a_resuelto() -> None:
    problema, parte, solicitud = con_tesis()
    anio = timezone.localdate().year
    resolver(parte.pk, revisor_de(problema), anio, f"  {REFERENCIA}  ", URL)
    for objeto in (problema, parte, solicitud):
        objeto.refresh_from_db()
    assert (problema.estado, parte.estado) == ("resuelto", "resuelta")
    assert (parte.anio_resuelta, parte.referencia) == (anio, REFERENCIA)
    # La tesis aceptada sigue siendo la que resolvió la parte.
    assert solicitud.estado == "aceptada"


def test_resolver_anota_la_causa_antes_del_cambio_de_estado() -> None:
    problema, parte, solicitud = con_tesis()
    revisor = revisor_de(problema)
    antes = problema.eventos.count()
    resolver(parte.pk, revisor, 2025, REFERENCIA, URL)
    assert pasos(problema)[antes:] == [
        ("parte_resuelta", revisor.pk, solicitud.solicitante_id, parte.titulo),
        ("seguimiento", revisor.pk, None, "Resuelto"),
    ]


def test_resolver_una_parte_con_otras_libres_deja_el_problema_en_desarrollo() -> None:
    problema, parte, _ = con_tesis()
    crear_parte(problema, titulo="Otra parte")
    resolver(parte.pk, revisor_de(problema), 2025, REFERENCIA, URL)
    problema.refresh_from_db()
    assert problema.estado == "en_desarrollo"


def test_resolver_una_parte_heredada_sin_solicitud_funciona() -> None:
    problema = asignado_en_estado(crear_autor(), "en_desarrollo")
    parte = problema.partes.get()
    parte.estado = "en_desarrollo"
    parte.save(update_fields=["estado"])
    resolver(parte.pk, revisor_de(problema), 2024, REFERENCIA, URL)
    parte.refresh_from_db()
    problema.refresh_from_db()
    assert (parte.estado, problema.estado) == ("resuelta", "resuelto")


def test_resolver_sin_referencia_no_cambia_nada() -> None:
    problema, parte, _ = con_tesis()
    with pytest.raises(DatoInvalido) as error:
        resolver(parte.pk, revisor_de(problema), 2025, "  ", URL)
    parte.refresh_from_db()
    assert str(error.value) == ERROR_REFERENCIA
    assert (parte.estado, parte.anio_resuelta, parte.referencia) == ("en_desarrollo", None, "")


def test_resolver_con_un_anio_futuro_no_cambia_nada() -> None:
    problema, parte, _ = con_tesis()
    with pytest.raises(DatoInvalido):
        resolver(parte.pk, revisor_de(problema), timezone.localdate().year + 1, REFERENCIA, URL)
    parte.refresh_from_db()
    assert parte.estado == "en_desarrollo"


def test_la_base_no_admite_constancia_en_una_parte_que_no_esta_resuelta() -> None:
    _, parte, _ = con_tesis()
    with pytest.raises(IntegrityError), transaction.atomic():
        Parte.objects.filter(pk=parte.pk).update(anio_resuelta=2025)


# --- permisos y estados ---


@pytest.mark.parametrize("accion", ["liberar", "resolver"])
@pytest.mark.parametrize("quien", ["autor", "investigador_ajeno", "tesista"])
def test_quien_no_revisa_el_problema_no_libera_ni_resuelve(accion: str, quien: str) -> None:
    problema, parte, _ = con_tesis()
    actores = {
        "autor": problema.autor,
        "investigador_ajeno": crear_investigador(crear_institucion("Otra institución")),
        "tesista": crear_tesista("curiosa@ejemplo.cu"),
    }
    actor = actores[quien]
    with pytest.raises(PermissionDenied):
        if accion == "liberar":
            liberar(parte.pk, actor, URL)
        else:
            resolver(parte.pk, actor, 2025, REFERENCIA, URL)
    parte.refresh_from_db()
    assert parte.estado == "en_desarrollo"


@pytest.mark.parametrize("accion", ["liberar", "resolver"])
def test_el_admin_libera_y_resuelve_aunque_no_sea_el_asignado(accion: str) -> None:
    problema, parte, _ = con_tesis()
    admin = crear_admin()
    assert problema.asignado != admin
    if accion == "liberar":
        liberar(parte.pk, admin, URL)
    else:
        resolver(parte.pk, admin, 2025, REFERENCIA, URL)
    parte.refresh_from_db()
    assert parte.estado == ("libre" if accion == "liberar" else "resuelta")


@pytest.mark.parametrize("accion", ["liberar", "resolver"])
@pytest.mark.parametrize("estado", ["libre", "resuelta"])
def test_solo_se_libera_o_resuelve_una_parte_en_desarrollo(accion: str, estado: str) -> None:
    problema, parte, _ = con_tesis()
    Parte.objects.filter(pk=parte.pk).update(
        estado=estado,
        **({"anio_resuelta": 2025, "referencia": "x"} if estado == "resuelta" else {}),
    )
    with pytest.raises(TransicionInvalida) as error:
        if accion == "liberar":
            liberar(parte.pk, revisor_de(problema), URL)
        else:
            resolver(parte.pk, revisor_de(problema), 2025, REFERENCIA, URL)
    assert str(error.value) == ERROR_NO_EN_DESARROLLO.format(titulo=parte.titulo, estado=estado)


@pytest.mark.parametrize("accion", ["liberar", "resolver"])
def test_no_se_libera_ni_resuelve_en_un_problema_sin_publicar(accion: str) -> None:
    problema = asignado_en_estado(crear_autor(), "pendiente")
    parte = crear_parte(problema, estado="en_desarrollo")
    with pytest.raises(TransicionInvalida) as error:
        if accion == "liberar":
            liberar(parte.pk, revisor_de(problema), URL)
        else:
            resolver(parte.pk, revisor_de(problema), 2025, REFERENCIA, URL)
    assert str(error.value) == ERROR_RESOLVER_NO_PUBLICO


@pytest.mark.parametrize("accion", ["liberar", "resolver"])
def test_una_parte_que_no_existe_es_404(accion: str) -> None:
    with pytest.raises(Http404):
        if accion == "liberar":
            liberar(0, crear_admin(), URL)
        else:
            resolver(0, crear_admin(), 2025, REFERENCIA, URL)


# --- completar la constancia de una parte heredada ya resuelta ---


def heredada_resuelta() -> tuple[Problema, Parte]:
    """Como la dejó la migración del nivel: resuelta, sin solicitud ni constancia."""
    problema = asignado_en_estado(crear_autor(), "resuelto")
    Parte.objects.filter(problema=problema).update(estado="resuelta")
    return problema, problema.partes.get()


def test_resolver_completa_la_constancia_de_una_heredada_ya_resuelta() -> None:
    problema, parte = heredada_resuelta()
    revisor = revisor_de(problema)
    resolver(parte.pk, revisor, 2019, REFERENCIA, URL)
    parte.refresh_from_db()
    problema.refresh_from_db()
    assert (parte.estado, parte.anio_resuelta, parte.referencia) == ("resuelta", 2019, REFERENCIA)
    assert problema.estado == "resuelto"
    # El estado no cambia: queda la constancia, sin un seguimiento nuevo.
    assert pasos(problema) == [("parte_resuelta", revisor.pk, None, parte.titulo)]


def test_una_constancia_ya_completada_no_se_sobrescribe() -> None:
    problema, parte = heredada_resuelta()
    resolver(parte.pk, revisor_de(problema), 2019, REFERENCIA, URL)
    with pytest.raises(TransicionInvalida):
        resolver(parte.pk, revisor_de(problema), 2020, "Otra referencia", URL)
    parte.refresh_from_db()
    assert (parte.anio_resuelta, parte.referencia) == (2019, REFERENCIA)


def test_una_heredada_resuelta_no_se_libera() -> None:
    problema, parte = heredada_resuelta()
    with pytest.raises(TransicionInvalida):
        liberar(parte.pk, revisor_de(problema), URL)
    parte.refresh_from_db()
    assert parte.estado == "resuelta"
