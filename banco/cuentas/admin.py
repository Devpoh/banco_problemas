"""Panel para gestionar instituciones y asignar roles."""

from typing import TYPE_CHECKING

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


@admin.register(Institucion)
class InstitucionAdmin(BaseInstitucionAdmin):
    actions = None
    show_facets = admin.ShowFacets.NEVER
    list_display = ("nombre", "siglas", "activa")
    list_filter = ("activa",)
    search_fields = ("nombre", "siglas")
    search_help_text = "Busca por nombre o siglas."


@admin.register(Usuario)
class UsuarioAdmin(BaseUsuarioAdmin):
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
