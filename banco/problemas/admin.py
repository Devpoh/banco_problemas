"""Panel: temáticas y proyectos se gestionan; los problemas solo se consultan."""

from typing import TYPE_CHECKING

from django.contrib import admin
from django.http import HttpRequest

from banco.cuentas.admin import DesplegablesEnEspanol
from banco.problemas.models import Problema, Proyecto, Tematica

# Estas clases solo admiten genéricos en los stubs de mypy, no al ejecutar.
if TYPE_CHECKING:
    BaseTematicaAdmin = admin.ModelAdmin[Tematica]
    BaseProyectoAdmin = admin.ModelAdmin[Proyecto]
    BaseProblemaAdmin = admin.ModelAdmin[Problema]
else:
    BaseTematicaAdmin = BaseProyectoAdmin = BaseProblemaAdmin = admin.ModelAdmin

CAMPOS_PROBLEMA = (
    "titulo",
    "estado",
    "institucion",
    "tematicas",
    "proyecto",
    "autor",
    "anonimo",
    "descripcion",
    "justificacion",
    "palabras_clave",
    "entidad_beneficiaria",
    "motivo",
    "fusionado_en",
    "responsable",
    "asignado",
    "creado",
    "actualizado",
)


@admin.register(Tematica)
class TematicaAdmin(BaseTematicaAdmin):
    actions = None
    list_display = ("nombre", "slug")
    search_fields = ("nombre",)
    search_help_text = "Busca por nombre."
    prepopulated_fields = {"slug": ("nombre",)}


@admin.register(Proyecto)
class ProyectoAdmin(DesplegablesEnEspanol, BaseProyectoAdmin):
    actions = None
    show_facets = admin.ShowFacets.NEVER
    list_display = ("nombre", "tematica", "institucion")
    list_filter = ("institucion", "tematica")
    list_select_related = ("tematica", "institucion")
    search_fields = ("nombre",)
    search_help_text = "Busca por nombre."


@admin.register(Problema)
class ProblemaAdmin(BaseProblemaAdmin):
    """Solo lectura: editar aquí se saltaría las reglas de `flujo` y `servicios`."""

    actions = None
    show_facets = admin.ShowFacets.NEVER
    list_display = ("titulo", "estado", "institucion", "creado")
    list_filter = ("estado", "institucion")
    list_select_related = ("institucion",)
    search_fields = ("titulo",)
    search_help_text = "Busca por título."
    fields = CAMPOS_PROBLEMA
    readonly_fields = CAMPOS_PROBLEMA

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Problema | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Problema | None = None) -> bool:
        return False
