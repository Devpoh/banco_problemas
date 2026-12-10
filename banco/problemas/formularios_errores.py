"""Reúne los errores de una pantalla para avisarlos arriba, con el id de cada campo."""

from typing import Any, NamedTuple

from django.core.exceptions import NON_FIELD_ERRORS
from django.forms.formsets import DELETION_FIELD_NAME


class Aviso(NamedTuple):
    texto: str
    # Id del control al que lleva el enlace; vacío si el error no es de ningún campo.
    ancla: str


def errores_de(formulario: Any, grupo: str = "", ancla_general: str = "") -> list[Aviso]:
    """`grupo` distingue formularios con campos iguales (devolver y rechazar, o cada parte)."""
    if formulario is None:
        return []
    antes = f"{grupo}. " if grupo else ""
    avisos = []
    for nombre, errores in formulario.errors.items():
        campo = None if nombre == NON_FIELD_ERRORS else formulario[nombre]
        if campo is None or campo.is_hidden:
            etiqueta, ancla = "", ancla_general
        else:
            etiqueta = f"{str(campo.label).rstrip('.')}: "
            # Un grupo de casillas no tiene id propio: se lleva a la primera.
            ancla = campo.id_for_label or f"{campo.auto_id}_0"
        avisos += [Aviso(f"{antes}{etiqueta}{error}", ancla) for error in errores]
    return avisos


def errores_de_partes(formset: Any) -> list[Aviso]:
    if formset is None:
        return []
    avisos = [Aviso(str(error), "") for error in formset.non_form_errors()]
    for numero, fila in enumerate(formset.forms, start=1):
        errores = errores_de(fila, f"Parte {numero}")
        # Lo que se va a borrar no impide guardar, aunque le falten datos.
        if errores and not fila.cleaned_data.get(DELETION_FIELD_NAME):
            avisos += errores
    return avisos
