"""Nombre y apellidos: se piden al registrarse y se cambian en «Mi nombre»."""

from typing import Any

from django import forms
from django.core.exceptions import ValidationError
from django.http import HttpRequest

# El largo de `first_name` y `last_name` en el usuario de Django.
MAX_NOMBRE = 150
ERROR_CORREO_EN_NOMBRE = "Escribe tu nombre, no tu correo: este texto se muestra en público."


def _sin_correo(valor: str) -> None:
    # El correo nunca se muestra en público, tampoco disfrazado de nombre.
    if "@" in valor:
        raise ValidationError(ERROR_CORREO_EN_NOMBRE)


def _campo(etiqueta: str, autocompletar: str) -> forms.CharField:
    return forms.CharField(
        label=etiqueta,
        max_length=MAX_NOMBRE,
        validators=[_sin_correo],
        widget=forms.TextInput(attrs={"autocomplete": autocompletar}),
    )


class NombreForm(forms.Form):
    first_name = _campo("Nombre", "given-name")
    last_name = _campo("Apellidos", "family-name")


class RegistroForm(NombreForm):
    """Lo que se añade al registro de allauth, cuyo adaptador ya guarda estos dos campos."""

    field_order = [  # noqa: RUF012 — Django lo declara en la instancia
        "first_name",
        "last_name",
        "email",
        "password1",
        "password2",
    ]

    def signup(self, request: HttpRequest, user: Any) -> None:
        """allauth lo exige; no queda nada por guardar."""
