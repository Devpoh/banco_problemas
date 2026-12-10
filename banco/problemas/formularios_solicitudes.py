"""Formulario para pedir una parte como tema de tesis."""

from django import forms

from banco.problemas.models import MAX_NOMBRE, MAX_TITULO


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
