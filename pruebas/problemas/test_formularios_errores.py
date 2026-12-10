from django import forms

from banco.problemas.formularios_errores import Aviso, errores_de, errores_de_partes

OBLIGATORIO = "Este campo es obligatorio."


class Ejemplo(forms.Form):
    motivo = forms.CharField(label="Motivo para el autor")
    confirmar = forms.BooleanField(label="Entiendo que no se puede deshacer.")
    temas = forms.MultipleChoiceField(
        label="Temáticas", choices=[("a", "A")], widget=forms.CheckboxSelectMultiple
    )
    marca = forms.CharField(widget=forms.HiddenInput)


class Fila(forms.Form):
    titulo = forms.CharField(label="Título de la parte")
    nota = forms.CharField(label="Nota", required=False)


class SoloUna(forms.BaseFormSet):
    def clean(self):
        if any(f.cleaned_data.get("nota") == "repetida" for f in self.forms):
            raise forms.ValidationError("Hay una nota repetida.")


Filas = forms.formset_factory(Fila, formset=SoloUna, extra=2, can_delete=True)


def filas(*valores):
    datos = {"partes-TOTAL_FORMS": str(len(valores)), "partes-INITIAL_FORMS": "0"}
    for numero, campos in enumerate(valores):
        datos |= {f"partes-{numero}-{nombre}": valor for nombre, valor in campos.items()}
    return Filas(datos, prefix="partes")


def test_un_formulario_sin_enviar_o_ausente_no_avisa_de_nada():
    assert errores_de(Ejemplo()) == []
    assert errores_de(None) == []


def test_cada_error_lleva_su_etiqueta_y_el_id_del_campo():
    formulario = Ejemplo({"marca": "x"}, prefix=None)

    assert errores_de(formulario) == [
        Aviso(f"Motivo para el autor: {OBLIGATORIO}", "id_motivo"),
        # La etiqueta termina en punto: no puede quedar «.:».
        Aviso(f"Entiendo que no se puede deshacer: {OBLIGATORIO}", "id_confirmar"),
        # Un grupo de casillas no tiene id propio: se salta a la primera.
        Aviso(f"Temáticas: {OBLIGATORIO}", "id_temas_0"),
    ]


def test_el_prefijo_y_el_nombre_del_grupo_distinguen_dos_formularios_iguales():
    formulario = Ejemplo(
        {"rechazar-confirmar": "on", "rechazar-temas": ["a"], "rechazar-marca": "x"},
        prefix="rechazar",
    )

    assert errores_de(formulario, "Rechazar") == [
        Aviso(f"Rechazar. Motivo para el autor: {OBLIGATORIO}", "id_rechazar-motivo")
    ]


def test_lo_que_no_es_de_un_campo_visible_sale_sin_enlace_o_con_el_que_se_indique():
    formulario = Ejemplo({"motivo": "m", "confirmar": "on", "temas": ["a"]})
    formulario.add_error(None, "No se pudo asignar.")

    assert errores_de(formulario) == [
        Aviso(OBLIGATORIO, ""),
        Aviso("No se pudo asignar.", ""),
    ]
    assert errores_de(formulario, "Reparto", "id_destinatario") == [
        Aviso(f"Reparto. {OBLIGATORIO}", "id_destinatario"),
        Aviso("Reparto. No se pudo asignar.", "id_destinatario"),
    ]


def test_las_partes_dicen_en_que_fila_esta_el_error():
    formset = filas({"titulo": "Uno"}, {"nota": "algo"})

    assert errores_de_partes(formset) == [
        Aviso(f"Parte 2. Título de la parte: {OBLIGATORIO}", "id_partes-1-titulo")
    ]


def test_una_fila_marcada_para_borrar_no_avisa():
    formset = filas({"nota": "algo", "DELETE": "on"})

    assert formset.is_valid()
    assert errores_de_partes(formset) == []


def test_el_error_de_todo_el_conjunto_sale_primero_y_sin_enlace():
    formset = filas({"titulo": "Uno", "nota": "repetida"})

    assert errores_de_partes(formset) == [Aviso("Hay una nota repetida.", "")]


def test_sin_partes_o_sin_enviar_no_avisa():
    assert errores_de_partes(None) == []
    assert errores_de_partes(Filas(prefix="partes")) == []
