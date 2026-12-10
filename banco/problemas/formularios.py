"""Formularios de proponer y corregir. Nunca aceptan autor, estado ni clasificación."""

from typing import Any

from django import forms

from banco.cuentas.models import Institucion, Usuario
from banco.problemas.consultas import (
    candidatas_a_principal,
    instituciones_del_catalogo,
    proyectos_del_catalogo,
    tematicas_del_catalogo,
)
from banco.problemas.consultas_reparto import destinatarios_de
from banco.problemas.flujo import ETIQUETAS_ESTADO, ORDEN_SEGUIMIENTO
from banco.problemas.models import (
    MAX_PALABRAS_CLAVE,
    Adjunto,
    Nivel,
    Problema,
    Proyecto,
    Tematica,
)
from banco.problemas.servicios import CAMPOS_PROPUESTA
from banco.problemas.servicios_revision import CAMPOS_REVISION
from banco.problemas.validadores import MAX_ADJUNTOS, MAX_MB_ADJUNTO

ALTO_DESCRIPCION = 6
ALTO_JUSTIFICACION = 5
ALTO_MOTIVO = 3
MAX_MOTIVO = 2000
MAX_CANDIDATAS_VISIBLES = 50
MAX_TEXTO_BUSQUEDA = 100
TEXTO_CONFIRMAR = "Entiendo que esta decisión no se puede deshacer."
AYUDA_ADJUNTOS = (
    f"PDF, DOCX, PNG o JPG. Hasta {MAX_ADJUNTOS} archivos de {MAX_MB_ADJUNTO} MB cada uno."
)


class SeleccionMultiple(forms.FileInput):
    allow_multiple_selected = True


class ArchivosField(forms.FileField):
    """Varios archivos en un mismo campo; el contenido real lo comprueba `servicios`."""

    widget = SeleccionMultiple

    def clean(self, data: Any, initial: Any = None) -> list[Any]:
        archivos = data if isinstance(data, list | tuple) else [data]
        return [
            super(ArchivosField, self).clean(archivo, initial) for archivo in archivos if archivo
        ]


# Los formularios de Django solo son genéricos para mypy, no en ejecución: sin subíndice.
class CampoProyecto(forms.ModelChoiceField):  # type: ignore[type-arg]
    def label_from_instance(self, obj: Any) -> str:
        return f"{obj.nombre} ({obj.institucion.siglas})"


class CampoAdjuntos(forms.ModelMultipleChoiceField):  # type: ignore[type-arg]
    def label_from_instance(self, obj: Any) -> str:
        return str(obj.nombre_original)


class ProblemaForm(forms.ModelForm):  # type: ignore[type-arg]
    institucion = forms.ModelChoiceField(
        queryset=Institucion.objects.filter(activa=True),
        empty_label="Elige una institución",
        label="Institución",
        help_text="La institución cuyos investigadores revisarán tu propuesta.",
    )
    proyecto = CampoProyecto(
        queryset=Proyecto.objects.select_related("institucion"),
        required=False,
        empty_label="Sin proyecto",
        label="Proyecto (opcional)",
        help_text="Elige uno de la misma institución si el problema forma parte de un proyecto.",
    )
    adjuntos = ArchivosField(required=False, label="Adjuntos (opcional)", help_text=AYUDA_ADJUNTOS)

    class Meta:
        model = Problema
        fields = CAMPOS_PROPUESTA
        labels = {
            "palabras_clave": "Palabras clave",
            "entidad_beneficiaria": "Entidad beneficiaria",
        }
        help_texts = {
            "titulo": "Una frase clara que diga qué hay que resolver.",
            "descripcion": "¿Qué ocurre y a quién afecta?",
            "justificacion": "¿Por qué vale la pena resolverlo y qué cambiaría si se resolviera?",
            "palabras_clave": f"Separadas por comas. Máximo {MAX_PALABRAS_CLAVE} caracteres.",
            "entidad_beneficiaria": "Quién se beneficiaría de la solución.",
            "anonimo": "Tu nombre no aparecerá en el catálogo público.",
        }
        widgets = {
            "descripcion": forms.Textarea(attrs={"rows": ALTO_DESCRIPCION}),
            "justificacion": forms.Textarea(attrs={"rows": ALTO_JUSTIFICACION}),
        }


class CorregirForm(ProblemaForm):
    quitar = CampoAdjuntos(
        queryset=Adjunto.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Quitar adjuntos actuales",
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # Solo los suyos y de este problema: otro id no es una opción válida.
        self.fields["quitar"].queryset = self.instance.adjuntos.filter(  # type: ignore[attr-defined]
            de_revision=False
        )


class RevisionForm(forms.ModelForm):  # type: ignore[type-arg]
    """Lo que un revisor corrige y clasifica. Nunca toca autor, estado, institución ni anonimato."""

    proyecto = CampoProyecto(
        queryset=Proyecto.objects.none(),
        required=False,
        empty_label="Sin proyecto",
        label="Proyecto (opcional)",
    )
    tematicas = forms.ModelMultipleChoiceField(
        queryset=Tematica.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Temáticas",
        help_text="Al menos una para publicar.",
    )
    adjuntos = ArchivosField(
        required=False, label="Añadir documentos (opcional)", help_text=AYUDA_ADJUNTOS
    )
    quitar = CampoAdjuntos(
        queryset=Adjunto.objects.none(), required=False, widget=forms.CheckboxSelectMultiple
    )

    class Meta:
        model = Problema
        fields = (*CAMPOS_REVISION, "tematicas")
        labels = {
            "palabras_clave": "Palabras clave",
            "entidad_beneficiaria": "Entidad beneficiaria",
        }
        widgets = {
            "descripcion": forms.Textarea(attrs={"rows": ALTO_DESCRIPCION}),
            "justificacion": forms.Textarea(attrs={"rows": ALTO_JUSTIFICACION}),
        }

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # Solo proyectos de su institución: otro id no es una opción válida.
        self.fields["proyecto"].queryset = Proyecto.objects.filter(  # type: ignore[attr-defined]
            institucion_id=self.instance.institucion_id
        ).select_related("institucion")
        self.fields["quitar"].queryset = self.instance.adjuntos.all()  # type: ignore[attr-defined]


class MotivoForm(forms.Form):
    motivo = forms.CharField(
        label="Motivo para el autor",
        max_length=MAX_MOTIVO,
        widget=forms.Textarea(attrs={"rows": ALTO_MOTIVO}),
    )


class RechazoForm(MotivoForm):
    confirmar = forms.BooleanField(label=TEXTO_CONFIRMAR)


class CampoPrincipal(forms.ModelChoiceField):  # type: ignore[type-arg]
    def label_from_instance(self, obj: Any) -> str:
        return f"{obj.titulo} ({obj.get_estado_display()})"


class FusionForm(forms.Form):
    principal = CampoPrincipal(
        queryset=Problema.objects.none(),
        empty_label="Elige la propuesta principal",
        label="Propuesta principal",
        help_text=(
            f"Se muestran hasta {MAX_CANDIDATAS_VISIBLES}. Si no aparece, búscala por título."
        ),
    )
    confirmar = forms.BooleanField(label=TEXTO_CONFIRMAR)

    def __init__(
        self, *args: Any, problema: Problema, revisor: Usuario, buscar: str = "", **kwargs: Any
    ) -> None:
        super().__init__(*args, **kwargs)
        campo: Any = self.fields["principal"]
        candidatas = candidatas_a_principal(problema, revisor)
        # Se valida contra todas; la lista solo pinta unas pocas para que la página no pese.
        campo.queryset = candidatas
        visibles = candidatas.filter(titulo__icontains=buscar) if buscar else candidatas
        campo.choices = [
            ("", campo.empty_label),
            *(
                (candidata.pk, campo.label_from_instance(candidata))
                for candidata in visibles.only("titulo", "estado")[:MAX_CANDIDATAS_VISIBLES]
            ),
        ]


class CampoDestinatario(forms.ModelChoiceField):  # type: ignore[type-arg]
    def label_from_instance(self, obj: Any) -> str:
        # Solo lo ve el admin, que ya conoce los correos: sin nombre no habría cómo distinguir.
        return f"{obj.get_full_name() or obj.email} ({obj.get_rol_display()})"


class AsignarForm(forms.Form):
    destinatario = CampoDestinatario(
        queryset=Usuario.objects.none(), empty_label="Elige quién la revisa", label="Asignar a"
    )
    confirmar_propia = forms.BooleanField(
        required=False, label="Asignársela aunque sea quien la envió."
    )

    def __init__(self, *args: Any, problema: Problema, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["destinatario"].queryset = destinatarios_de(problema)  # type: ignore[attr-defined]


class FiltrosCatalogoForm(forms.Form):
    """Filtros del catálogo, por GET. Un valor inválido se ignora: nunca debe tumbar la página."""

    texto = forms.CharField(
        label="Buscar por palabra",
        required=False,
        max_length=MAX_TEXTO_BUSQUEDA,
        widget=forms.TextInput(
            attrs={
                "type": "search",
                "autocomplete": "off",
                "placeholder": "Busca por palabra: redes, seguridad, aprendizaje…",
            }
        ),
    )
    nivel = forms.ChoiceField(
        label="Nivel", required=False, choices=[("", "Todos"), *Nivel.choices]
    )
    institucion = forms.ModelChoiceField(
        label="Institución",
        required=False,
        queryset=instituciones_del_catalogo(),
        empty_label="Todas",
    )
    tematica = forms.ModelChoiceField(
        label="Temática",
        required=False,
        queryset=tematicas_del_catalogo(),
        empty_label="Todas",
    )
    proyecto = forms.ModelChoiceField(
        label="Proyecto",
        required=False,
        queryset=proyectos_del_catalogo(),
        empty_label="Todos",
    )
    estado = forms.ChoiceField(
        label="Estado",
        required=False,
        choices=[
            ("", "Todos"),
            *((estado.value, ETIQUETAS_ESTADO[estado.value]) for estado in ORDEN_SEGUIMIENTO),
        ],
    )
