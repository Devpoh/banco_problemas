"""Rutas propias de la cuenta; el resto de «cuentas/» es de allauth."""

from django.urls import path

from banco.cuentas import vistas

urlpatterns = [
    path("nombre/", vistas.mi_nombre, name="mi_nombre"),
]
