"""Panel para gestionar instituciones y asignar roles."""

from typing import TYPE_CHECKING, Any

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from banco.cuentas.models import Institucion, Usuario

# Estas clases solo admiten genéricos en los stubs de mypy, no al ejecutar.
if TYPE_CHECKING:
    BaseInstitucionAdmin = admin.ModelAdmin[Institucion]
    BaseUsuarioAdmin = UserAdmin[Usuario]
else:
    BaseInstitucionAdmin = admin.ModelAdmin
    BaseUsuarioAdmin = UserAdmin

OPCION_VACIA = "Elige una opción"


class DesplegablesEnEspanol:
    """Django 6.1 no trae traducida la opción vacía de sus desplegables."""

    def formfield_for_foreignkey(self, db_field: Any, request: Any, **kwargs: Any) -> Any:
        kwargs.setdefault("empty_label", OPCION_VACIA)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)  # type: ignore[misc]


@admin.register(Institucion)
class InstitucionAdmin(BaseInstitucionAdmin):
    actions = None
    show_facets = admin.ShowFacets.NEVER
    list_display = ("nombre", "siglas", "activa")
    list_filter = ("activa",)
    search_fields = ("nombre", "siglas")
    search_help_text = "Busca por nombre o siglas."


@admin.register(Usuario)
class UsuarioAdmin(DesplegablesEnEspanol, BaseUsuarioAdmin):
    actions = None
    show_facets = admin.ShowFacets.NEVER
    ordering = ("email",)
    list_display = ("email", "first_name", "last_name", "rol", "institucion", "is_active")
    list_filter = ("rol", "institucion", "is_active")
    search_fields = ("email", "first_name", "last_name")
    search_help_text = "Busca por correo, nombre o apellidos."
    readonly_fields = ("last_login", "date_joined")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Datos personales", {"fields": ("first_name", "last_name")}),
        ("Acceso", {"fields": ("rol", "institucion", "is_active")}),
        ("Fechas", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "usable_password", "password1", "password2"),
            },
        ),
        ("Acceso", {"fields": ("rol", "institucion")}),
    )
