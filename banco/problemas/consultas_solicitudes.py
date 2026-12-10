"""Lecturas de las solicitudes de tesis: lo que decide quien revisa, lo que pidió cada persona y lo público."""  # noqa: E501

from django.db.models import Count, Prefetch, Q, QuerySet

from banco.cuentas.models import Usuario
from banco.problemas.flujo import EstadoSolicitud
from banco.problemas.models import Parte, Problema, Solicitud

# Nombre del atributo que deja `partes_con_tesis` en cada parte: la solicitud aceptada, si hay.
ATRIBUTO_TESIS = "tesis_aceptada"


def con_solicitudes_por_decidir(problemas: QuerySet[Problema]) -> QuerySet[Problema]:
    """Los problemas que tienen alguna solicitud pendiente, con cuántas (`por_decidir`)."""
    pendiente = Q(partes__solicitudes__estado=EstadoSolicitud.PENDIENTE.value)
    return problemas.annotate(por_decidir=Count("partes__solicitudes", filter=pendiente)).filter(
        por_decidir__gt=0
    )


def numero_por_decidir(problemas: QuerySet[Problema]) -> int:
    """Cuántas solicitudes pendientes hay en esos problemas: lo que cuenta la campana."""
    return Solicitud.objects.filter(
        estado=EstadoSolicitud.PENDIENTE.value, parte__problema__in=problemas
    ).count()


def partes_con_solicitudes(problema: Problema) -> QuerySet[Parte]:
    """Las partes del problema con todas sus solicitudes, las más antiguas primero."""
    return Parte.objects.filter(problema=problema).prefetch_related(
        Prefetch("solicitudes", queryset=Solicitud.objects.select_related("solicitante"))
    )


def solicitudes_de(usuario: Usuario) -> QuerySet[Solicitud]:
    """Lo que pidió esta persona, lo más reciente primero."""
    return (
        Solicitud.objects.filter(solicitante=usuario)
        .select_related("parte__problema")
        .order_by("-creado", "-id")
    )


def partes_con_tesis() -> QuerySet[Parte]:
    """Las partes con su tesis aceptada (en `tesis_aceptada`): solo lo que muestra el público."""
    aceptadas = Solicitud.objects.filter(estado=EstadoSolicitud.ACEPTADA.value).select_related(
        "solicitante"
    )
    return Parte.objects.prefetch_related(
        Prefetch("solicitudes", queryset=aceptadas, to_attr=ATRIBUTO_TESIS)
    )
