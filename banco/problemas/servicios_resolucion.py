"""Cerrar el ciclo de una parte: liberarla si se abandona o resolverla con su constancia."""

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.utils import timezone

from banco.cuentas.models import Usuario
from banco.problemas.flujo import (
    EstadoParte,
    EstadoSolicitud,
    validar_parte_en_desarrollo,
    validar_resolucion,
)
from banco.problemas.models import MAX_NOMBRE, Evento, Parte, Problema, Solicitud
from banco.problemas.permisos import puede_revisar
from banco.problemas.servicios import registrar
from banco.problemas.servicios_estado import recalcular
from banco.problemas.validadores import validar_datos_resolucion


def _bloquear(parte_id: int, revisor: Usuario) -> tuple[Parte, Problema, Solicitud | None]:
    """Bloquea el problema y lee ya bloqueado la parte y la tesis aceptada, si la tiene.

    Una parte heredada no tiene solicitud: también se libera y se resuelve.
    """
    previa = Parte.objects.filter(pk=parte_id).first()
    if previa is None:
        raise Http404
    problema = Problema.objects.select_for_update().get(pk=previa.problema_id)
    if not puede_revisar(revisor, problema):
        raise PermissionDenied
    parte = Parte.objects.get(pk=parte_id)
    tesis = (
        Solicitud.objects.select_related("solicitante")
        .filter(parte=parte, estado=EstadoSolicitud.ACEPTADA.value)
        .first()
    )
    return parte, problema, tesis


@transaction.atomic
def liberar(parte_id: int, revisor: Usuario, url_seguimiento: str) -> Parte:
    """Tesis abandonada: la parte vuelve a estar libre y la solicitud aceptada deja de contar."""
    parte, problema, tesis = _bloquear(parte_id, revisor)
    validar_parte_en_desarrollo(problema.estado, parte.titulo, parte.estado)
    parte.estado = EstadoParte.LIBRE.value
    parte.save(update_fields=["estado"])
    if tesis is not None:
        tesis.estado = EstadoSolicitud.LIBERADA.value
        tesis.save(update_fields=["estado"])
    registrar(
        problema,
        Evento.Tipo.PARTE_LIBERADA,
        revisor,
        destinatario=tesis.solicitante if tesis else None,
        detalle=parte.titulo[:MAX_NOMBRE],
    )
    # La causa queda anotada antes que el cambio de estado que provoca.
    recalcular(problema, revisor, url_seguimiento)
    return parte


@transaction.atomic
def resolver(
    parte_id: int, revisor: Usuario, anio: int | None, referencia: str, url_seguimiento: str
) -> Parte:
    """La tesis se defendió: la parte queda resuelta con el año y el enlace o referencia."""
    parte, problema, tesis = _bloquear(parte_id, revisor)
    validar_resolucion(
        problema.estado,
        parte.titulo,
        parte.estado,
        tiene_constancia=parte.anio_resuelta is not None,
    )
    validar_datos_resolucion(anio, referencia, timezone.localdate().year)
    parte.estado = EstadoParte.RESUELTA.value
    parte.anio_resuelta = anio
    parte.referencia = referencia.strip()
    parte.save(update_fields=["estado", "anio_resuelta", "referencia"])
    registrar(
        problema,
        Evento.Tipo.PARTE_RESUELTA,
        revisor,
        destinatario=tesis.solicitante if tesis else None,
        detalle=parte.titulo[:MAX_NOMBRE],
    )
    recalcular(problema, revisor, url_seguimiento)
    return parte
