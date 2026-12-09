"""Lecturas de problemas que se reutilizan: propuestas del autor, colas de revisión y catálogo."""

import unicodedata
from functools import reduce
from operator import add
from typing import NamedTuple

from django.contrib.postgres.lookups import Unaccent
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db.models import Prefetch, QuerySet

from banco.cuentas.models import Institucion, Usuario
from banco.cuentas.roles import Rol
from banco.problemas.flujo import ESTADOS_ABIERTOS, ESTADOS_PUBLICOS, Estado
from banco.problemas.models import Problema, Proyecto, Tematica

PROPUESTAS_POR_PAGINA = 20
FILAS_POR_PAGINA_COLA = 25
CATALOGO_POR_PAGINA = 20
# Búsqueda en español: raíces de palabras y sin distinguir tildes. Pesos: A > B > C > D.
CONFIG_BUSQUEDA = "spanish"
CAMPOS_BUSQUEDA = (
    ("titulo", "A"),
    ("palabras_clave", "B"),
    ("entidad_beneficiaria", "C"),
    ("descripcion", "C"),
    ("justificacion", "D"),
)
_ESTADOS_PUBLICOS = sorted(estado.value for estado in ESTADOS_PUBLICOS)
# Lo que lleva más tiempo esperando va primero; lo ya decidido, lo más reciente.
ORDEN_ESPERA = ("creado", "id")
ORDEN_RECIENTES = ("-actualizado", "-id")


class Bandeja(NamedTuple):
    etiqueta: str
    estados: tuple[str, ...]
    orden: tuple[str, str]
    vacia: str


BANDEJA_INICIAL = "pendientes"
BANDEJAS: dict[str, Bandeja] = {
    BANDEJA_INICIAL: Bandeja(
        "Pendientes",
        (Estado.PENDIENTE.value,),
        ORDEN_ESPERA,
        "No hay propuestas esperando revisión.",
    ),
    "devueltas": Bandeja(
        "Devueltas",
        (Estado.DEVUELTA.value,),
        ORDEN_ESPERA,
        "Ningún autor tiene una corrección pendiente.",
    ),
    "publicadas": Bandeja(
        "Publicadas",
        tuple(sorted(estado.value for estado in ESTADOS_PUBLICOS)),
        ORDEN_RECIENTES,
        "Todavía no se ha publicado ningún problema.",
    ),
    "cerradas": Bandeja(
        "Cerradas",
        (Estado.FUSIONADA.value, Estado.RECHAZADA.value),
        ORDEN_RECIENTES,
        "No hay propuestas rechazadas ni fusionadas.",
    ),
}


def propuestas_de(usuario: Usuario) -> QuerySet[Problema]:
    """Las propuestas del propio autor, las más nuevas primero, en cualquier estado."""
    return (
        Problema.objects.filter(autor=usuario)
        .select_related("institucion", "fusionado_en")
        .prefetch_related("adjuntos")
    )


def _alcance(revisor: Usuario) -> QuerySet[Problema]:
    """Misma regla que `permisos.puede_revisar`, expresada como filtro."""
    if revisor.rol == Rol.ADMIN:
        return Problema.objects.all()
    if revisor.rol == Rol.INVESTIGADOR:
        return Problema.objects.filter(institucion_id=revisor.institucion_id)
    return Problema.objects.none()


def cola_de(revisor: Usuario, nombre_bandeja: str) -> QuerySet[Problema]:
    bandeja = BANDEJAS[nombre_bandeja]
    return (
        _alcance(revisor)
        .filter(estado__in=bandeja.estados)
        .select_related("institucion")
        .order_by(*bandeja.orden)
    )


def ficha_de_revision() -> QuerySet[Problema]:
    """Todo lo que muestra la pantalla de revisión, sin una consulta por relación."""
    return Problema.objects.select_related(
        "institucion", "autor", "proyecto", "fusionado_en", "responsable"
    ).prefetch_related(
        "adjuntos",
        "tematicas",
        Prefetch("fusionados", queryset=Problema.objects.select_related("autor")),
    )


def candidatas_a_principal(problema: Problema) -> QuerySet[Problema]:
    return (
        Problema.objects.filter(
            institucion_id=problema.institucion_id,
            estado__in=sorted(estado.value for estado in ESTADOS_ABIERTOS),
        )
        .exclude(pk=problema.pk)
        .order_by("titulo", "id")
    )


def sin_acentos(texto: str) -> str:
    """«Informática» y «informatica» deben encontrarse entre sí."""
    return "".join(
        letra for letra in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(letra)
    )


# Solo lo que lleva a algún resultado: un filtro vacío no aporta nada.
def instituciones_del_catalogo() -> QuerySet[Institucion]:
    return Institucion.objects.filter(problemas__estado__in=_ESTADOS_PUBLICOS).distinct()


def tematicas_del_catalogo() -> QuerySet[Tematica]:
    return Tematica.objects.filter(problemas__estado__in=_ESTADOS_PUBLICOS).distinct()


def proyectos_del_catalogo() -> QuerySet[Proyecto]:
    return Proyecto.objects.filter(problemas__estado__in=_ESTADOS_PUBLICOS).distinct()


def catalogo(
    *,
    texto: str = "",
    nivel: str = "",
    institucion: Institucion | None = None,
    tematica: Tematica | None = None,
    proyecto: Proyecto | None = None,
    estado: str = "",
) -> QuerySet[Problema]:
    """Problemas públicos, filtrados. Nunca devuelve uno que no sea público, pida lo que pida."""
    estados = [estado] if estado in _ESTADOS_PUBLICOS else _ESTADOS_PUBLICOS
    resultado = (
        Problema.objects.filter(estado__in=estados)
        .select_related("institucion")
        .prefetch_related("tematicas")
    )
    if nivel:
        resultado = resultado.filter(nivel=nivel)
    if institucion:
        resultado = resultado.filter(institucion=institucion)
    if tematica:
        resultado = resultado.filter(tematicas=tematica)
    if proyecto:
        resultado = resultado.filter(proyecto=proyecto)
    texto = sin_acentos(texto).strip()
    if not texto:
        return resultado.order_by(*ORDEN_RECIENTES)
    vector = _vector_de_busqueda()
    consulta = SearchQuery(texto, config=CONFIG_BUSQUEDA, search_type="websearch")
    return (
        resultado.annotate(vector=vector)
        .filter(vector=consulta)
        .annotate(relevancia=SearchRank(vector, consulta))
        .order_by("-relevancia", *ORDEN_RECIENTES)
    )


def _vector_de_busqueda() -> SearchVector:
    partes = (
        SearchVector(Unaccent(campo), weight=peso, config=CONFIG_BUSQUEDA)
        for campo, peso in CAMPOS_BUSQUEDA
    )
    return reduce(add, partes)


def autores_publicos(problema: Problema) -> list[str]:
    """Quién se acredita en público: el autor y los de lo fusionado en él, salvo el anonimato."""
    nombres: dict[int, str] = {}
    for origen in (problema, *problema.fusionados.all()):
        if not origen.anonimo:
            nombres.setdefault(origen.autor_id, str(origen.autor))
    return list(nombres.values())


def ficha_publica() -> QuerySet[Problema]:
    """Todo lo que muestra el detalle público, solo de problemas públicos."""
    return (
        Problema.objects.filter(estado__in=_ESTADOS_PUBLICOS)
        .select_related("institucion", "autor", "proyecto")
        .prefetch_related(
            "adjuntos",
            "tematicas",
            Prefetch("fusionados", queryset=Problema.objects.select_related("autor")),
        )
    )
