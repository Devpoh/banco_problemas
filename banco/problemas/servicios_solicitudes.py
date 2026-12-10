"""Solicitudes de tesis: pedir una parte libre, y aceptarla o rechazarla quien revisa."""

from functools import partial

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404

from banco.cuentas.models import Usuario
from banco.problemas import correos
from banco.problemas.flujo import (
    EstadoParte,
    EstadoSolicitud,
    validar_decision_solicitud,
    validar_solicitud,
)
from banco.problemas.models import MAX_NOMBRE, Evento, Parte, Problema, Solicitud
from banco.problemas.permisos import puede_revisar, puede_solicitar
from banco.problemas.servicios import correo_verificado, registrar
from banco.problemas.servicios_estado import recalcular
from banco.problemas.validadores import DatoInvalido, validar_datos_tesis

ERROR_YA_SOLICITADA = "Ya solicitaste esta parte: espera la decisión de quien revisa."


def _bloquear(solicitud_id: int) -> tuple[Solicitud, Problema]:
    """Bloquea el problema, como todo cambio de partes, y lee la solicitud ya bloqueado."""
    previa = Solicitud.objects.select_related("parte").filter(pk=solicitud_id).first()
    if previa is None:
        raise Http404
    problema = Problema.objects.select_for_update().get(pk=previa.parte.problema_id)
    solicitud = Solicitud.objects.select_related("parte", "solicitante").get(pk=solicitud_id)
    return solicitud, problema


def _decidir(solicitud_id: int, revisor: Usuario) -> tuple[Solicitud, Problema]:
    solicitud, problema = _bloquear(solicitud_id)
    if not puede_revisar(revisor, problema):
        raise PermissionDenied
    validar_decision_solicitud(solicitud.estado)
    return solicitud, problema


def _rechazar(
    solicitud: Solicitud, problema: Problema, revisor: Usuario, url_seguimiento: str
) -> None:
    solicitud.estado = EstadoSolicitud.RECHAZADA.value
    solicitud.save(update_fields=["estado"])
    registrar(
        problema,
        Evento.Tipo.TESIS_RECHAZADA,
        revisor,
        destinatario=solicitud.solicitante,
        detalle=solicitud.parte.titulo[:MAX_NOMBRE],
    )
    transaction.on_commit(partial(correos.avisar_solicitud, solicitud.pk, url_seguimiento))


@transaction.atomic
def solicitar(
    parte_id: int,
    solicitante: Usuario,
    titulo_tesis: str,
    tutor: str,
    segundo_nombre: str,
) -> Solicitud:
    if not puede_solicitar(solicitante, correo_verificado(solicitante)):
        raise PermissionDenied
    previa = Parte.objects.filter(pk=parte_id).first()
    if previa is None:
        raise Http404
    problema = Problema.objects.select_for_update().get(pk=previa.problema_id)
    # Ya bloqueado: el estado de la parte es el vigente, no el que se leyó antes.
    parte = Parte.objects.get(pk=parte_id)
    validar_solicitud(problema.estado, parte.titulo, parte.estado)
    validar_datos_tesis(titulo_tesis, tutor)
    if Solicitud.objects.filter(
        parte=parte, solicitante=solicitante, estado=EstadoSolicitud.PENDIENTE.value
    ).exists():
        raise DatoInvalido(ERROR_YA_SOLICITADA)
    solicitud = Solicitud.objects.create(
        parte=parte,
        solicitante=solicitante,
        titulo_tesis=titulo_tesis.strip(),
        tutor=tutor.strip(),
        segundo_nombre=segundo_nombre.strip(),
    )
    registrar(
        problema,
        Evento.Tipo.TESIS_SOLICITADA,
        solicitante,
        detalle=parte.titulo[:MAX_NOMBRE],
    )
    return solicitud


@transaction.atomic
def aceptar(solicitud_id: int, revisor: Usuario, url_seguimiento: str) -> Solicitud:
    """Una tesis por parte: al aceptar una, la parte se ocupa y las demás pendientes se rechazan."""
    solicitud, problema = _decidir(solicitud_id, revisor)
    parte = solicitud.parte
    validar_solicitud(problema.estado, parte.titulo, parte.estado)
    solicitud.estado = EstadoSolicitud.ACEPTADA.value
    solicitud.save(update_fields=["estado"])
    parte.estado = EstadoParte.EN_DESARROLLO.value
    parte.save(update_fields=["estado"])
    registrar(
        problema,
        Evento.Tipo.TESIS_ACEPTADA,
        revisor,
        destinatario=solicitud.solicitante,
        detalle=parte.titulo[:MAX_NOMBRE],
    )
    transaction.on_commit(partial(correos.avisar_solicitud, solicitud.pk, url_seguimiento))
    # La parte ocupada puede mover el estado del problema; se anota después de la causa.
    recalcular(problema, revisor, url_seguimiento)
    otras = (
        Solicitud.objects.select_related("parte", "solicitante")
        .filter(parte=parte, estado=EstadoSolicitud.PENDIENTE.value)
        .exclude(pk=solicitud.pk)
    )
    for otra in otras:
        _rechazar(otra, problema, revisor, url_seguimiento)
    return solicitud


@transaction.atomic
def rechazar(solicitud_id: int, revisor: Usuario, url_seguimiento: str) -> Solicitud:
    solicitud, problema = _decidir(solicitud_id, revisor)
    _rechazar(solicitud, problema, revisor, url_seguimiento)
    return solicitud
