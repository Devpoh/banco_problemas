"""Formularios de la tesis: pedir una parte y, quien revisa, liberarla o resolverla."""

from typing import Any

from django import forms
from django.utils import timezone

from banco.problemas.models import MAX_NOMBRE, MAX_TITULO
from banco.problemas.validadores import MAX_REFERENCIA, MIN_ANIO_TESIS


class SolicitudForm(forms.Form):
    titulo_tesis = forms.CharField(
        label="Título de tu tesis",
        max_length=MAX_TITULO,
        help_text="Cómo se llamará tu trabajo. Se publica junto a tu nombre cuando te la acepten.",
    )
    tutor = forms.CharField(
        label="Tutor",
        max_length=MAX_NOMBRE,
        help_text="Nombre de quien te tutorará. Es obligatorio.",
    )
    segundo_nombre = forms.CharField(
        label="Segundo nombre, si la tesis es en dúo",
        max_length=MAX_NOMBRE,
        required=False,
        help_text="Nombre de la otra persona que hará la tesis contigo. Se publica también.",
    )


class LiberarForm(forms.Form):
    confirmar = forms.BooleanField(label="Confirmo que esta tesis ya no se está haciendo.")


class ResolverForm(forms.Form):
    anio = forms.IntegerField(label="Año de la tesis", min_value=MIN_ANIO_TESIS)
    referencia = forms.CharField(
        label="Enlace o referencia de la tesis",
        max_length=MAX_REFERENCIA,
        help_text="La dirección web de la tesis o dónde consultarla.",
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # Solo ayuda del navegador: el tope lo exige el servicio con la fecha del servidor.
        self.fields["anio"].widget.attrs["max"] = timezone.localdate().year
