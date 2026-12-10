"""Decisiones de quien revisa. Cada una bloquea la fila y vuelve a comprobar el permiso."""

from collections.abc import Mapping, Sequence
from functools import partial
from typing import Any

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404

from banco.cuentas.models import Usuario
from banco.problemas import correos
from banco.problemas.flujo import (
    Estado,
    TransicionInvalida,
    destinos_de_seguimiento,
    validar_aprobacion,
    validar_edicion,
    validar_fusion,
    validar_transicion,
)
from banco.problemas.models import Evento, Problema
from banco.problemas.permisos import puede_fusionar_en, puede_revisar
from banco.problemas.servicios import registrar
from banco.problemas.servicios_partes import FilaParte, niveles_de
from banco.problemas.servicios_partes import aplicar as aplicar_partes
from banco.problemas.validadores import validar_proyecto

# La institución y el anonimato no están: los decide el autor, que puede cambiarlos al corregir.
CAMPOS_REVISION = (
    "titulo",
    "descripcion",
    "justificacion",
    "palabras_clave",
    "entidad_beneficiaria",
    "proyecto",
)
ERROR_SEGUIMIENTO = "Un problema «{origen}» no admite ese cambio de seguimiento."
EVENTO_AL_CERRAR: dict[str, Evento.Tipo] = {
    Estado.DEVUELTA.value: Evento.Tipo.DEVUELTA,
    Estado.RECHAZADA.value: Evento.Tipo.RECHAZADA,
}


def _bloquear(problema_id: int, revisor: Usuario) -> Problema:
    problema = Problema.objects.select_for_update().filter(pk=problema_id).first()
    if problema is None:
        raise Http404
    if not puede_revisar(revisor, problema):
        raise PermissionDenied
    return problema


def _avisar(problema: Problema, url_seguimiento: str) -> None:
    transaction.on_commit(partial(correos.avisar_decision, problema.pk, url_seguimiento))


def _aplicar_edicion(
    problema: Problema, datos: Mapping[str, Any], partes: Sequence[FilaParte]
) -> None:
    tematicas = list(datos["tematicas"])
    proyecto = datos["proyecto"]
    validar_proyecto(problema.institucion_id, proyecto.institucion_id if proyecto else None)
    for nombre in CAMPOS_REVISION:
        setattr(problema, nombre, datos[nombre])
    problema.save()
    problema.tematicas.set(tematicas)
    aplicar_partes(problema, partes)
    # Con las partes ya aplicadas; si falla, la transacción deshace también la edición.
    validar_edicion(problema.estado, niveles_de(problema), len(tematicas))


def _publicar(problema: Problema, revisor: Usuario, url_seguimiento: str) -> None:
    validar_aprobacion(problema.estado, niveles_de(problema), problema.tematicas.count())
    problema.estado = Estado.DISPONIBLE.value
    problema.responsable = revisor
    problema.save()
    registrar(problema, Evento.Tipo.APROBADA, revisor)
    _avisar(problema, url_seguimiento)


@transaction.atomic
def editar(
    problema_id: int,
    revisor: Usuario,
    datos: Mapping[str, Any],
    partes: Sequence[FilaParte] = (),
) -> Problema:
    problema = _bloquear(problema_id, revisor)
    _aplicar_edicion(problema, datos, partes)
    return problema


@transaction.atomic
def aprobar(problema_id: int, revisor: Usuario, url_seguimiento: str) -> Problema:
    problema = _bloquear(problema_id, revisor)
    _publicar(problema, revisor, url_seguimiento)
    return problema


@transaction.atomic
def editar_y_aprobar(
    problema_id: int,
    revisor: Usuario,
    datos: Mapping[str, Any],
    url_seguimiento: str,
    partes: Sequence[FilaParte] = (),
) -> Problema:
    """Todo o nada: si no se puede publicar, la edición tampoco queda guardada."""
    problema = _bloquear(problema_id, revisor)
    _aplicar_edicion(problema, datos, partes)
    _publicar(problema, revisor, url_seguimiento)
    return problema


def _cerrar_con_motivo(
    problema_id: int, revisor: Usuario, destino: Estado, motivo: str, url_seguimiento: str
) -> Problema:
    problema = _bloquear(problema_id, revisor)
    validar_transicion(problema.estado, destino, motivo=motivo)
    problema.estado = destino.value
    problema.motivo = motivo.strip()
    problema.save()
    registrar(problema, EVENTO_AL_CERRAR[destino.value], revisor)
    _avisar(problema, url_seguimiento)
    return problema


@transaction.atomic
def devolver(problema_id: int, revisor: Usuario, motivo: str, url_seguimiento: str) -> Problema:
    return _cerrar_con_motivo(problema_id, revisor, Estado.DEVUELTA, motivo, url_seguimiento)


@transaction.atomic
def rechazar(problema_id: int, revisor: Usuario, motivo: str, url_seguimiento: str) -> Problema:
    return _cerrar_con_motivo(problema_id, revisor, Estado.RECHAZADA, motivo, url_seguimiento)


@transaction.atomic
def fusionar(
    problema_id: int, principal_id: int, revisor: Usuario, url_seguimiento: str
) -> Problema:
    """Cierra la propuesta y la enlaza a la principal; cada autor conserva su crédito."""
    # En orden de id: dos fusiones cruzadas no pueden bloquearse entre sí.
    filas = {
        fila.pk: fila
        for fila in Problema.objects.select_for_update()
        .filter(pk__in=(problema_id, principal_id))
        .order_by("pk")
    }
    problema, principal = filas.get(problema_id), filas.get(principal_id)
    if problema is None or principal is None:
        raise Http404
    if not (puede_revisar(revisor, problema) and puede_fusionar_en(revisor, principal)):
        raise PermissionDenied
    validar_fusion(
        problema.pk,
        principal.pk,
        principal.estado,
        misma_institucion=problema.institucion_id == principal.institucion_id,
    )
    validar_transicion(problema.estado, Estado.FUSIONADA)
    # Sin cadenas: lo que ya colgaba de esta propuesta pasa a la nueva principal.
    problema.fusionados.update(fusionado_en=principal)
    problema.estado = Estado.FUSIONADA.value
    problema.fusionado_en = principal
    problema.save()
    registrar(problema, Evento.Tipo.FUSIONADA, revisor)
    _avisar(problema, url_seguimiento)
    return problema


@transaction.atomic
def cambiar_seguimiento(
    problema_id: int, revisor: Usuario, destino: str, url_seguimiento: str
) -> Problema:
    problema = _bloquear(problema_id, revisor)
    if destino not in destinos_de_seguimiento(problema.estado):
        raise TransicionInvalida(ERROR_SEGUIMIENTO.format(origen=problema.get_estado_display()))
    validar_transicion(
        problema.estado,
        destino,
        niveles=niveles_de(problema),
        num_tematicas=problema.tematicas.count(),
    )
    problema.estado = destino
    problema.save()
    registrar(
        problema, Evento.Tipo.SEGUIMIENTO, revisor, detalle=str(problema.get_estado_display())
    )
    _avisar(problema, url_seguimiento)
    return problema
