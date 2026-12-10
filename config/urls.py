"""Rutas del proyecto."""

from django.contrib import admin
from django.contrib.admin.views.decorators import staff_member_required
from django.urls import include, path
from django.views.generic import TemplateView

# El panel entra por allauth para heredar el límite de intentos y la verificación de correo.
admin.site.login = staff_member_required(  # type: ignore[method-assign]
    admin.site.login, login_url="account_login"
)

urlpatterns = [
    path("", TemplateView.as_view(template_name="inicio.html"), name="inicio"),
    path("admin/", admin.site.urls),
    path("cuentas/", include("banco.cuentas.urls")),
    path("cuentas/", include("allauth.urls")),
    path("", include("banco.problemas.urls")),
]
