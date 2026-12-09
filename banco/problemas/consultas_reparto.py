"""Lecturas del reparto: qué falta por asignar, a quién, y las fechas de cada paso."""

from collections.abc import Iterable
from datetime import datetime
from typing import Any

from django.db.models import F, OuterRef, Q, QuerySet, Subquery
from django.db.models.functions import Coalesce

from banco.cuentas.models import Usuario
from banco.cuentas.roles import Rol
from banco.problemas.flujo import Estado, esta_atrasada
from banco.problemas.models import Evento, Problema

# Misma regla que `permisos.puede_recibir` aplicada a quien ya la tiene.
_ASIGNACION_VIGENTE = Q(asignado__is_active=True) & (
    Q(asignado__rol=Rol.ADMIN)
    | Q(asignado__rol=Rol.INVESTIGADOR, asignado__institucion=F("institucion"))
)
_DECISIONES = (
    Evento.Tipo.APROBADA,
    Evento.Tipo.DEVUELTA,
    Evento.Tipo.RECHAZADA,
    Evento.Tipo.FUSIONADA,
)


def sin_asignar() -> QuerySet[Problema]:
    """Pendientes sin nadie que pueda revisarlas: nunca asignadas o con quien ya no puede."""
    return Problema.objects.filter(estado=Estado.PENDIENTE.value).exclude(_ASIGNACION_VIGENTE)


def destinatarios_de(problema: Problema) -> QuerySet[Usuario]:
    """Misma regla que `permisos.puede_recibir`, expresada como filtro."""
    return (
        Usuario.objects.filter(is_active=True)
        .filter(Q(rol=Rol.ADMIN) | Q(rol=Rol.INVESTIGADOR, institucion_id=problema.institucion_id))
        .order_by("first_name", "last_name", "email")
    )


def historial_de(problema: Problema) -> QuerySet[Evento]:
    return problema.eventos.select_related("actor", "destinatario")


def _ultimo(*tipos: Evento.Tipo) -> Subquery:
    eventos = Evento.objects.filter(problema=OuterRef("pk"), tipo__in=tipos)
    return Subquery(eventos.order_by("-momento", "-id").values("momento")[:1])


def con_tiempos(problemas: QuerySet[Problema]) -> QuerySet[Problema]:
    """Cuándo entró a pendiente, cuándo se asignó y cuándo se decidió."""
    return problemas.annotate(
        entro_en=Coalesce(_ultimo(Evento.Tipo.CORREGIDA), F("creado")),
        asignada_en=_ultimo(Evento.Tipo.ASIGNADA),
        decidida_en=_ultimo(*_DECISIONES),
    )


def marcar_plazos(filas: Iterable[Any], ahora: datetime) -> None:
    """Añade a cada fila de `con_tiempos` si está atrasada y cuándo se entregó la revisión."""
    for fila in filas:
        fila.atrasada = esta_atrasada(fila.estado, fila.entro_en, ahora)
        # Una decisión anterior a la última corrección ya no responde a lo que hay ahora.
        vigente = fila.decidida_en is not None and fila.decidida_en >= fila.entro_en
        fila.revisada_en = fila.decidida_en if vigente else None
