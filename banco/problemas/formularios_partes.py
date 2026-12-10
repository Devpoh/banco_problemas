"""Formularios de las partes de un problema: las sugiere el autor y las fija quien revisa."""

from typing import Any

from django import forms

from banco.problemas.flujo import TransicionInvalida, validar_borrado_parte
from banco.problemas.models import Nivel, Parte, Problema
from banco.problemas.servicios_partes import FilaParte

PREFIJO_PARTES = "partes"
MAX_PARTES = 20
# Filas vacías para añadir partes sin JavaScript; una fila que no se toca se ignora.
PARTES_EN_BLANCO = 3
ALTO_PARTE = 3


class ParteForm(forms.ModelForm):  # type: ignore[type-arg]
    class Meta:
        model = Parte
        fields = ("titulo", "descripcion", "nivel")
        labels = {"titulo": "Título de la parte", "descripcion": "Descripción", "nivel": "Nivel"}
        widgets = {"descripcion": forms.Textarea(attrs={"rows": ALTO_PARTE})}

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["nivel"].choices = [  # type: ignore[attr-defined]
            ("", "Sin clasificar"),
            *Nivel.choices,
        ]

    @property
    def motivo_sin_borrado(self) -> str:
        """Por qué esta parte ya guardada no se puede borrar; vacío si se puede."""
        parte = self.instance
        try:
            validar_borrado_parte(parte.titulo, parte.estado, len(parte.solicitudes.all()))
        except TransicionInvalida as error:
            return str(error)
        return ""


PartesFormSet = forms.inlineformset_factory(
    Problema,
    Parte,
    form=ParteForm,
    extra=PARTES_EN_BLANCO,
    can_delete=True,
    max_num=MAX_PARTES,
    validate_max=True,
)


def formulario_de_partes(
    problema: Problema, datos: Any = None, *, sugerir_titulo: bool = False
) -> Any:
    """El formset de un problema. Si aún no tiene partes, la primera sale con su título."""
    inicial = [{"titulo": problema.titulo}] if sugerir_titulo and problema.titulo else []
    return PartesFormSet(
        datos,
        instance=problema,
        prefix=PREFIJO_PARTES,
        initial=inicial,
        queryset=Parte.objects.prefetch_related("solicitudes"),
    )


def filas_de(formset: Any) -> list[FilaParte]:
    """Lo que dejó el formset ya válido, listo para `servicios_partes.aplicar`."""
    filas = []
    for formulario in formset.forms:
        datos = formulario.cleaned_data
        # Una fila sin tocar no trae nada: no es una parte.
        if not datos:
            continue
        if datos.get("DELETE"):
            filas.append(FilaParte(id=formulario.instance.pk, borrar=True))
            continue
        filas.append(
            FilaParte(
                id=formulario.instance.pk,
                titulo=datos["titulo"],
                descripcion=datos["descripcion"],
                nivel=datos["nivel"],
            )
        )
    return filas
