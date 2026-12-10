"""Qué campos aceptan los formularios y cómo tratan varios archivos."""

from typing import Any

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils.datastructures import MultiValueDict

from banco.problemas.formularios import (
    MAX_CANDIDATAS_VISIBLES,
    MAX_MOTIVO,
    MAX_TEXTO_BUSQUEDA,
    TEXTO_CONFIRMAR,
    ArchivosField,
    AsignarForm,
    CorregirForm,
    FiltrosCatalogoForm,
    FusionForm,
    MotivoForm,
    ProblemaForm,
    RechazoForm,
    RevisionForm,
)
from banco.problemas.models import Adjunto
from banco.problemas.servicios import CAMPOS_PROPUESTA
from banco.problemas.servicios_revision import CAMPOS_REVISION
from pruebas.problemas.ayudas import (
    crear_admin,
    crear_autor,
    crear_institucion,
    crear_problema,
    crear_proyecto,
    crear_tematica,
    en_estado,
    pdf,
)

pytestmark = pytest.mark.django_db
PROHIBIDOS = ("autor", "estado", "nivel", "motivo", "fusionado_en", "responsable", "tematicas")


def test_el_formulario_acepta_solo_los_campos_de_la_propuesta() -> None:
    campos = set(ProblemaForm().fields)
    assert campos == {*CAMPOS_PROPUESTA, "adjuntos"}
    assert not campos & set(PROHIBIDOS)


def test_corregir_agrega_solo_quitar() -> None:
    assert set(CorregirForm(instance=crear_problema(crear_autor())).fields) == {
        *CAMPOS_PROPUESTA,
        "adjuntos",
        "quitar",
    }


def test_el_proyecto_se_muestra_con_las_siglas_de_su_institucion() -> None:
    proyecto = crear_proyecto(crear_institucion())
    opciones = [etiqueta for _, etiqueta in ProblemaForm().fields["proyecto"].choices]
    assert f"{proyecto.nombre} (UÑ)" in opciones
    assert "Sin proyecto" in opciones


def test_sin_archivos_el_campo_devuelve_una_lista_vacia() -> None:
    assert ArchivosField(required=False).clean([]) == []
    assert ArchivosField(required=False).clean(None) == []


def test_varios_archivos_llegan_como_lista_en_orden() -> None:
    primero, segundo = pdf("a.pdf"), pdf("b.pdf")
    assert ArchivosField(required=False).clean([primero, segundo]) == [primero, segundo]


def test_el_widget_toma_todos_los_archivos_del_campo() -> None:
    archivos = MultiValueDict({"adjuntos": [pdf("a.pdf"), pdf("b.pdf")]})
    valor = ProblemaForm().fields["adjuntos"].widget.value_from_datadict({}, archivos, "adjuntos")
    assert [a.name for a in valor] == ["a.pdf", "b.pdf"]


def test_un_archivo_vacio_se_rechaza_en_el_formulario() -> None:
    campo = ArchivosField(required=False)
    with pytest.raises(ValidationError, match="vacío"):
        campo.clean([SimpleUploadedFile("vacio.pdf", b"")])


def datos_validos(**cambios: Any) -> dict[str, Any]:
    datos = {
        "titulo": "Detección de años atípicos",
        "descripcion": "Descripción",
        "justificacion": "Impacto",
        "palabras_clave": "datos",
        "entidad_beneficiaria": "UCI",
        "institucion": crear_institucion().pk,
    }
    return {**datos, **cambios}


def test_proponer_es_valido_sin_proyecto_ni_adjuntos() -> None:
    formulario = ProblemaForm(datos_validos())
    assert formulario.is_valid(), formulario.errors
    assert formulario.cleaned_data["proyecto"] is None
    assert formulario.cleaned_data["adjuntos"] == []
    assert formulario.cleaned_data["anonimo"] is False


def test_el_navegador_no_exige_adjuntos_ni_proyecto() -> None:
    formulario = ProblemaForm()
    assert "required" not in str(formulario["adjuntos"])
    assert "required" not in str(formulario["proyecto"])
    assert "multiple" in str(formulario["adjuntos"])
    assert "required" in str(formulario["titulo"])


def test_corregir_es_valido_sin_marcar_adjuntos_para_quitar() -> None:
    problema = crear_problema(crear_autor())
    Adjunto.objects.create(problema=problema, archivo=pdf(), nombre_original="a.pdf")
    formulario = CorregirForm(datos_validos(), instance=problema)
    assert formulario.is_valid(), formulario.errors
    assert list(formulario.cleaned_data["quitar"]) == []


def test_corregir_rechaza_quitar_un_adjunto_de_otro_problema() -> None:
    problema = crear_problema(crear_autor())
    ajeno = Adjunto.objects.create(
        problema=crear_problema(crear_autor("otro@ejemplo.cu")),
        archivo=pdf(),
        nombre_original="ajeno.pdf",
    )
    formulario = CorregirForm(datos_validos(quitar=[ajeno.pk]), instance=problema)
    assert not formulario.is_valid()
    assert "quitar" in formulario.errors


def test_quitar_ofrece_solo_los_adjuntos_del_problema() -> None:
    propio = crear_problema(crear_autor())
    ajeno = crear_problema(crear_autor("otro@ejemplo.cu"))
    mio = Adjunto.objects.create(problema=propio, archivo=pdf(), nombre_original="mio.pdf")
    Adjunto.objects.create(problema=ajeno, archivo=pdf(), nombre_original="ajeno.pdf")
    formulario = CorregirForm(instance=propio)
    assert list(formulario.fields["quitar"].queryset) == [mio]
    assert [etiqueta for _, etiqueta in formulario.fields["quitar"].choices] == ["mio.pdf"]


def test_el_autor_no_puede_marcar_lo_que_anadio_quien_revisa_y_quien_revisa_si() -> None:
    problema = crear_problema(crear_autor())
    mio = Adjunto.objects.create(problema=problema, archivo=pdf(), nombre_original="mio.pdf")
    guia = Adjunto.objects.create(
        problema=problema, archivo=pdf(), nombre_original="guia.pdf", de_revision=True
    )
    assert list(CorregirForm(instance=problema).fields["quitar"].queryset) == [mio]
    assert list(RevisionForm(instance=problema).fields["quitar"].queryset) == [mio, guia]


# --- revisión ---


def datos_revision(**cambios: Any) -> dict[str, Any]:
    datos = {
        "titulo": "Título revisado",
        "descripcion": "Descripción",
        "justificacion": "Impacto",
        "palabras_clave": "datos",
        "entidad_beneficiaria": "UCI",
        "proyecto": "",
        "tematicas": [],
    }
    return {**datos, **cambios}


def test_revision_acepta_solo_lo_revisable() -> None:
    campos = set(RevisionForm(instance=crear_problema(crear_autor())).fields)
    assert campos == {*CAMPOS_REVISION, "tematicas", "adjuntos", "quitar"}
    assert not campos & {"autor", "estado", "motivo", "fusionado_en", "responsable", "anonimo"}
    assert "institucion" not in campos


def test_revision_se_guarda_sin_tocar_los_documentos() -> None:
    formulario = RevisionForm(datos_revision(), instance=crear_problema(crear_autor()))
    assert formulario.is_valid(), formulario.errors
    assert formulario.cleaned_data["adjuntos"] == []
    assert list(formulario.cleaned_data["quitar"]) == []


def test_el_navegador_no_exige_documentos_al_revisar() -> None:
    formulario = RevisionForm(instance=crear_problema(crear_autor()))
    assert "required" not in str(formulario["adjuntos"])


def test_asignar_distingue_a_cada_persona_y_no_exige_confirmar() -> None:
    problema = crear_problema(crear_autor())
    admin = crear_admin()
    formulario = AsignarForm({"destinatario": admin.pk}, problema=problema)
    assert formulario.is_valid(), formulario.errors
    assert formulario.cleaned_data["confirmar_propia"] is False
    etiquetas = [str(etiqueta) for _, etiqueta in formulario.fields["destinatario"].choices]
    assert f"{admin.email} (Administrador)" in etiquetas
    admin.first_name = "Íñigo"
    admin.save()
    renovado = AsignarForm(problema=problema)
    etiquetas = [str(etiqueta) for _, etiqueta in renovado.fields["destinatario"].choices]
    assert "Íñigo (Administrador)" in etiquetas


def test_revision_ignora_estado_y_autor_que_lleguen_del_cliente() -> None:
    autor = crear_autor()
    problema = crear_problema(autor)
    intruso = crear_autor("intruso@ejemplo.cu")
    formulario = RevisionForm(
        datos_revision(estado="disponible", autor=intruso.pk, anonimo="on"), instance=problema
    )
    assert formulario.is_valid(), formulario.errors
    assert problema.estado == "pendiente"
    assert problema.autor == autor
    assert problema.anonimo is False


def test_revision_permite_dejar_sin_clasificar() -> None:
    formulario = RevisionForm(datos_revision(), instance=crear_problema(crear_autor()))
    assert formulario.is_valid(), formulario.errors
    assert list(formulario.cleaned_data["tematicas"]) == []
    assert formulario.cleaned_data["proyecto"] is None


def test_revision_ofrece_solo_proyectos_de_su_institucion() -> None:
    problema = crear_problema(crear_autor())
    propio = crear_proyecto(problema.institucion)
    ajeno = crear_proyecto(crear_institucion("Otra universidad"))
    formulario = RevisionForm(instance=problema)
    assert list(formulario.fields["proyecto"].queryset) == [propio]
    invalido = RevisionForm(datos_revision(proyecto=ajeno.pk), instance=problema)
    assert not invalido.is_valid()
    assert "proyecto" in invalido.errors


def test_revision_carga_las_tematicas_actuales() -> None:
    problema = crear_problema(crear_autor())
    tematica = crear_tematica()
    problema.tematicas.add(tematica)
    assert list(RevisionForm(instance=problema)["tematicas"].value()) == [tematica.pk]


def test_revision_no_exige_tematicas_en_el_html() -> None:
    formulario = RevisionForm(instance=crear_problema(crear_autor()))
    assert formulario.fields["tematicas"].required is False
    assert formulario.fields["proyecto"].required is False


@pytest.mark.parametrize("motivo", ["", "   ", "\n"])
def test_motivo_vacio_no_es_valido(motivo: str) -> None:
    formulario = MotivoForm({"motivo": motivo})
    assert not formulario.is_valid()
    assert "motivo" in formulario.errors


def test_motivo_en_el_limite_pasa_y_uno_mas_falla() -> None:
    assert MotivoForm({"motivo": "ñ" * MAX_MOTIVO}).is_valid()
    assert not MotivoForm({"motivo": "ñ" * (MAX_MOTIVO + 1)}).is_valid()


def test_rechazar_exige_confirmar() -> None:
    assert not RechazoForm({"motivo": "Duplicado"}).is_valid()
    assert RechazoForm({"motivo": "Duplicado", "confirmar": "on"}).is_valid()
    assert RechazoForm().fields["confirmar"].label == TEXTO_CONFIRMAR


def test_fusion_ofrece_las_candidatas_con_su_estado() -> None:
    problema = crear_problema(crear_autor())
    candidata = en_estado(crear_autor("berta@ejemplo.cu"), "disponible", titulo="Otra")
    formulario = FusionForm(problema=problema, revisor=crear_admin())
    assert list(formulario.fields["principal"].queryset) == [candidata]
    etiquetas = [etiqueta for _, etiqueta in formulario.fields["principal"].choices]
    assert etiquetas == ["Elige la propuesta principal", "Otra (Disponible)"]


def test_fusion_rechaza_la_propia_y_exige_confirmar() -> None:
    problema = crear_problema(crear_autor())
    candidata = crear_problema(crear_autor("berta@ejemplo.cu"))
    consigo = FusionForm(
        {"principal": problema.pk, "confirmar": "on"}, problema=problema, revisor=crear_admin()
    )
    assert "principal" in consigo.errors
    sin_confirmar = FusionForm(
        {"principal": candidata.pk}, problema=problema, revisor=crear_admin()
    )
    assert "confirmar" in sin_confirmar.errors
    assert FusionForm(
        {"principal": candidata.pk, "confirmar": "on"}, problema=problema, revisor=crear_admin()
    ).is_valid()


def crear_candidatas(cantidad: int) -> list[Any]:
    autor = crear_autor("berta@ejemplo.cu")
    return [crear_problema(autor, titulo=f"Candidata {numero:03d}") for numero in range(cantidad)]


def test_fusion_muestra_como_maximo_el_limite_justo() -> None:
    problema = crear_problema(crear_autor())
    candidatas = crear_candidatas(MAX_CANDIDATAS_VISIBLES + 1)
    opciones = list(
        FusionForm(problema=problema, revisor=crear_admin()).fields["principal"].choices
    )
    assert len(opciones) == MAX_CANDIDATAS_VISIBLES + 1
    assert opciones[0][0] == ""
    assert opciones[-1][0] == candidatas[MAX_CANDIDATAS_VISIBLES - 1].pk


def test_fusion_acepta_una_candidata_que_no_cabe_en_la_lista() -> None:
    problema = crear_problema(crear_autor())
    ultima = crear_candidatas(MAX_CANDIDATAS_VISIBLES + 1)[-1]
    formulario = FusionForm(
        {"principal": ultima.pk, "confirmar": "on"}, problema=problema, revisor=crear_admin()
    )
    assert formulario.is_valid(), formulario.errors
    assert formulario.cleaned_data["principal"] == ultima


def test_fusion_busca_por_titulo_sin_distinguir_mayusculas() -> None:
    problema = crear_problema(crear_autor())
    crear_candidatas(2)
    buscada = crear_problema(crear_autor("carla@ejemplo.cu"), titulo="Señales de radar")
    opciones = list(
        FusionForm(problema=problema, revisor=crear_admin(), buscar="SEÑALES")
        .fields["principal"]
        .choices
    )
    assert [valor for valor, _ in opciones] == ["", buscada.pk]


def test_fusion_con_busqueda_sigue_sin_ofrecer_la_propia_ni_lo_cerrado() -> None:
    problema = crear_problema(crear_autor(), titulo="Radar propio")
    en_estado(crear_autor("berta@ejemplo.cu"), "rechazada", titulo="Radar rechazado")
    opciones = list(
        FusionForm(problema=problema, revisor=crear_admin(), buscar="Radar")
        .fields["principal"]
        .choices
    )
    assert [valor for valor, _ in opciones] == [""]


# --- Filtros del catálogo ---


def filtros(**datos: Any) -> FiltrosCatalogoForm:
    formulario = FiltrosCatalogoForm(datos)
    formulario.is_valid()
    return formulario


def test_filtros_acepta_cada_filtro_valido() -> None:
    institucion = crear_institucion()
    publico = en_estado(crear_autor(), "disponible", proyecto=crear_proyecto(institucion))
    tematica = crear_tematica()
    formulario = filtros(
        texto="redes",
        nivel="maestria",
        institucion=institucion.pk,
        tematica=tematica.pk,
        proyecto=publico.proyecto_id,
        estado="resuelto",
    )
    assert formulario.is_valid(), formulario.errors
    assert formulario.cleaned_data == {
        "texto": "redes",
        "nivel": "maestria",
        "institucion": institucion,
        "tematica": tematica,
        "proyecto": publico.proyecto,
        "estado": "resuelto",
    }


def test_filtros_sin_datos_es_valido_y_no_filtra() -> None:
    formulario = filtros()
    assert formulario.is_valid()
    assert not any(formulario.cleaned_data.values())


@pytest.mark.parametrize("estado", ["pendiente", "devuelta", "rechazada", "fusionada", "inventado"])
def test_filtros_no_acepta_estados_que_no_son_publicos(estado: str) -> None:
    formulario = filtros(estado=estado)
    assert "estado" in formulario.errors
    assert "estado" not in formulario.cleaned_data


@pytest.mark.parametrize("nivel", ["licenciatura", "Maestria", "maestría", "<b>"])
def test_filtros_ignora_un_nivel_desconocido(nivel: str) -> None:
    formulario = filtros(nivel=nivel)
    assert "nivel" in formulario.errors
    assert "nivel" not in formulario.cleaned_data


@pytest.mark.parametrize("valor", ["abc", "-1", "0", "999999", "\x00", "1; drop", " "])
@pytest.mark.parametrize("campo", ["institucion", "tematica", "proyecto"])
def test_filtros_ignora_un_identificador_que_no_existe_o_no_es_numero(
    campo: str, valor: str
) -> None:
    crear_proyecto(crear_institucion())
    formulario = filtros(**{campo: valor})
    assert campo not in formulario.cleaned_data or not formulario.cleaned_data[campo]


def test_filtros_no_ofrece_una_institucion_sin_problemas_publicos() -> None:
    sin_publicados = crear_institucion("Sin publicados")
    crear_problema(crear_autor(), institucion=sin_publicados)
    formulario = filtros(institucion=sin_publicados.pk)
    assert "institucion" in formulario.errors


def test_filtros_texto_con_el_largo_justo_es_valido_y_uno_mas_no() -> None:
    assert filtros(texto="a" * MAX_TEXTO_BUSQUEDA).is_valid()
    sobrepasado = filtros(texto="a" * (MAX_TEXTO_BUSQUEDA + 1))
    assert "texto" in sobrepasado.errors
    assert "texto" not in sobrepasado.cleaned_data


def test_filtros_texto_con_caracter_nulo_se_ignora_sin_romper() -> None:
    formulario = filtros(texto="redes\x00datos")
    assert "texto" in formulario.errors


def test_filtros_un_valor_malo_no_invalida_los_buenos() -> None:
    formulario = filtros(nivel="inventado", texto="redes")
    assert formulario.cleaned_data["texto"] == "redes"


def test_filtros_ofrece_solo_estados_publicos_en_orden() -> None:
    opciones = [valor for valor, _ in FiltrosCatalogoForm().fields["estado"].choices]  # type: ignore[attr-defined]
    assert opciones == ["", "disponible", "en_desarrollo", "resuelto"]


def test_filtros_las_listas_solo_ofrecen_lo_que_tiene_problemas_publicos() -> None:
    publicada = crear_institucion("Con publicados")
    en_estado(crear_autor(), "disponible", institucion=publicada)
    crear_institucion("Vacía")
    campo: Any = FiltrosCatalogoForm().fields["institucion"]
    assert list(campo.queryset) == [publicada]
