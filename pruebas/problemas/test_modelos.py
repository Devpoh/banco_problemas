"""Lo que la base de datos garantiza aunque un servicio falle: estados, fusión y borrados."""

import re
from pathlib import Path
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.forms import modelform_factory

from banco.cuentas.models import Institucion, Usuario
from banco.problemas.flujo import Estado, EstadoParte
from banco.problemas.models import (
    Adjunto,
    Nivel,
    Parte,
    Problema,
    ProblemaTematica,
    Proyecto,
    Solicitud,
    Tematica,
    ruta_adjunto,
)
from pruebas.problemas.ayudas import crear_solicitud

pytestmark = pytest.mark.django_db
RUTA_SEGURA = re.compile(r"^adjuntos/[0-9a-f]{32}\.pdf$")


def crear_institucion(nombre: str = "Universidad de Ñames") -> Institucion:
    return Institucion.objects.get_or_create(nombre=nombre, defaults={"siglas": "UÑ"})[0]


def crear_usuario(correo: str = "autor@ejemplo.cu") -> Usuario:
    return Usuario.objects.create_user(correo, "Clave-de-prueba-2026", first_name="Ana")


def crear_tematica(nombre: str = "Señales") -> Tematica:
    return Tematica.objects.create(nombre=nombre, slug=f"t-{Tematica.objects.count()}")


def crear_problema(**campos: Any) -> Problema:
    datos: dict[str, Any] = {
        "titulo": "Detección de años atípicos",
        "descripcion": "Descripción",
        "justificacion": "Impacto",
        "palabras_clave": "datos, señales",
        "entidad_beneficiaria": "UCI",
        "institucion": crear_institucion(),
        **campos,
    }
    if "autor" not in datos:
        datos["autor"] = crear_usuario(f"autor{Usuario.objects.count()}@ejemplo.cu")
    return Problema.objects.create(**datos)


def test_problema_nuevo_queda_pendiente_sin_clasificar() -> None:
    problema = crear_problema()
    assert problema.estado == Estado.PENDIENTE
    assert not problema.partes.exists()
    assert problema.anonimo is False
    assert problema.fusionado_en is None
    assert str(problema) == "Detección de años atípicos"


@pytest.mark.parametrize(
    "campos",
    [
        {"estado": "pendiente"},
        {"estado": "devuelta", "motivo": "Falta contexto"},
        {"estado": "rechazada", "motivo": "Fuera de alcance"},
        {"estado": "disponible"},
        {"estado": "en_desarrollo"},
        {"estado": "resuelto"},
    ],
)
def test_estado_con_sus_datos_se_guarda(campos: dict[str, str]) -> None:
    problema = crear_problema(**campos)
    problema.refresh_from_db()
    assert problema.estado == campos["estado"]


def test_fusionada_con_principal_se_guarda() -> None:
    principal = crear_problema()
    fusionada = crear_problema(estado="fusionada", fusionado_en=principal)
    assert list(principal.fusionados.all()) == [fusionada]


@pytest.mark.parametrize(
    ("campos", "regla"),
    [
        ({"estado": "inventado"}, "problema_estado_valido"),
        ({"estado": "devuelta"}, "problema_devuelto_o_rechazado_con_motivo"),
        ({"estado": "rechazada"}, "problema_devuelto_o_rechazado_con_motivo"),
        ({"estado": "fusionada"}, "problema_fusion_coherente"),
    ],
)
def test_la_base_rechaza_un_estado_incoherente(campos: dict[str, str], regla: str) -> None:
    institucion = crear_institucion()
    autor = crear_usuario()
    with pytest.raises(IntegrityError, match=regla), transaction.atomic():
        crear_problema(institucion=institucion, autor=autor, **campos)


def test_una_parte_nueva_queda_libre_y_su_nivel_puede_esperar() -> None:
    parte = Parte.objects.create(problema=crear_problema(), titulo="Primera parte")
    assert parte.estado == EstadoParte.LIBRE
    assert parte.nivel == ""
    assert str(parte) == "Primera parte"


@pytest.mark.parametrize(
    ("campos", "regla"),
    [
        ({"estado": "inventado"}, "parte_estado_valido"),
        ({"nivel": "infantil"}, "parte_nivel_valido"),
    ],
)
def test_la_base_rechaza_una_parte_incoherente(campos: dict[str, str], regla: str) -> None:
    problema = crear_problema()
    with pytest.raises(IntegrityError, match=regla), transaction.atomic():
        Parte.objects.create(problema=problema, titulo="Parte", **campos)


def test_las_partes_se_listan_en_el_orden_en_que_se_crearon() -> None:
    problema = crear_problema()
    for titulo in ("Segunda", "Primera"):
        Parte.objects.create(problema=problema, titulo=titulo)
    assert [parte.titulo for parte in problema.partes.all()] == ["Segunda", "Primera"]


def test_borrar_un_problema_borra_sus_partes() -> None:
    problema = crear_problema()
    Parte.objects.create(problema=problema, titulo="Parte")
    problema.delete()
    assert not Parte.objects.exists()


def test_no_fusionada_con_principal_falla() -> None:
    principal = crear_problema()
    autor = crear_usuario("otro@ejemplo.cu")
    with pytest.raises(IntegrityError, match="problema_fusion_coherente"), transaction.atomic():
        crear_problema(autor=autor, fusionado_en=principal)


def test_un_problema_no_se_fusiona_consigo() -> None:
    problema = crear_problema()
    with pytest.raises(IntegrityError, match="problema_no_fusionado_consigo"), transaction.atomic():
        Problema.objects.filter(pk=problema.pk).update(estado="fusionada", fusionado_en=problema.pk)


def test_un_formulario_del_modelo_nunca_ofrece_estado_autor_ni_fusion() -> None:
    formulario = modelform_factory(Problema, fields="__all__")
    assert {"estado", "autor", "fusionado_en"}.isdisjoint(formulario.base_fields)


def test_misma_tematica_dos_veces_en_un_problema_falla() -> None:
    problema = crear_problema()
    tematica = crear_tematica()
    ProblemaTematica.objects.create(problema=problema, tematica=tematica)
    with pytest.raises(IntegrityError, match="problema_tematica_unica"), transaction.atomic():
        ProblemaTematica.objects.create(problema=problema, tematica=tematica)


def test_las_tematicas_se_asignan_por_la_relacion() -> None:
    problema = crear_problema()
    tematica = crear_tematica()
    problema.tematicas.add(tematica)
    assert list(tematica.problemas.all()) == [problema]


def test_nombre_de_proyecto_se_repite_solo_entre_instituciones() -> None:
    tematica = crear_tematica()
    una = crear_institucion()
    otra = crear_institucion("Otra institución")
    Proyecto.objects.create(nombre="Señales", tematica=tematica, institucion=una)
    Proyecto.objects.create(nombre="Señales", tematica=tematica, institucion=otra)
    with (
        pytest.raises(IntegrityError, match="proyecto_nombre_unico_por_institucion"),
        transaction.atomic(),
    ):
        Proyecto.objects.create(nombre="Señales", tematica=tematica, institucion=una)


def test_no_se_borra_una_tematica_en_uso() -> None:
    problema = crear_problema()
    tematica = crear_tematica()
    problema.tematicas.add(tematica)
    with pytest.raises(ProtectedError):
        tematica.delete()
    assert problema.tematicas.count() == 1


def test_se_borra_una_tematica_sin_uso() -> None:
    tematica = crear_tematica()
    tematica.delete()
    assert not Tematica.objects.exists()


def test_no_se_borra_un_proyecto_en_uso() -> None:
    proyecto = Proyecto.objects.create(
        nombre="Señales", tematica=crear_tematica(), institucion=crear_institucion()
    )
    crear_problema(proyecto=proyecto)
    with pytest.raises(ProtectedError):
        proyecto.delete()


def test_no_se_borra_la_institucion_de_un_problema() -> None:
    otra = crear_institucion("Otra institución")
    crear_problema(institucion=otra)
    with pytest.raises(ProtectedError):
        otra.delete()


def test_no_se_borra_un_autor_con_propuestas() -> None:
    autor = crear_usuario()
    crear_problema(autor=autor)
    with pytest.raises(ProtectedError):
        autor.delete()


def test_no_se_borra_una_principal_con_fusionadas() -> None:
    principal = crear_problema()
    crear_problema(estado="fusionada", fusionado_en=principal)
    with pytest.raises(ProtectedError):
        principal.delete()


def test_borrar_al_responsable_deja_el_problema_sin_responsable() -> None:
    responsable = crear_usuario("responsable@ejemplo.cu")
    problema = crear_problema(responsable=responsable)
    responsable.delete()
    problema.refresh_from_db()
    assert problema.responsable is None


@pytest.mark.parametrize("nombre", ["Año SEÑAL.PDF", "../../../etc/tesis.pdf", "a b.pdf"])
def test_la_ruta_del_adjunto_no_usa_el_nombre_del_cliente(nombre: str) -> None:
    assert RUTA_SEGURA.match(ruta_adjunto(Adjunto(), nombre))


def test_dos_adjuntos_con_el_mismo_nombre_no_comparten_ruta() -> None:
    assert ruta_adjunto(Adjunto(), "a.pdf") != ruta_adjunto(Adjunto(), "a.pdf")


def test_adjunto_guarda_ruta_segura_y_nombre_original(tmp_path: Path, settings: Any) -> None:
    settings.MEDIA_ROOT = tmp_path
    adjunto = Adjunto.objects.create(
        problema=crear_problema(),
        archivo=SimpleUploadedFile("Año.PDF", b"%PDF-1.7"),
        nombre_original="Año.PDF",
    )
    assert RUTA_SEGURA.match(adjunto.archivo.name)
    assert (tmp_path / adjunto.archivo.name).read_bytes() == b"%PDF-1.7"
    assert str(adjunto) == "Año.PDF"


def test_borrar_un_problema_borra_sus_adjuntos_y_relaciones(tmp_path: Path, settings: Any) -> None:
    settings.MEDIA_ROOT = tmp_path
    problema = crear_problema()
    tematica = crear_tematica()
    problema.tematicas.add(tematica)
    Adjunto.objects.create(
        problema=problema, archivo=SimpleUploadedFile("a.pdf", b"%PDF-"), nombre_original="a.pdf"
    )
    problema.delete()
    assert not Adjunto.objects.exists()
    assert not ProblemaTematica.objects.exists()
    assert Tematica.objects.filter(pk=tematica.pk).exists()


def test_los_niveles_del_problema_son_los_de_sus_partes_sin_repetir_y_en_orden() -> None:
    problema = crear_problema()
    for nivel in (Nivel.DOCTORADO, Nivel.PREGRADO, Nivel.DOCTORADO, ""):
        Parte.objects.create(problema=problema, titulo="Parte", nivel=nivel)
    assert problema.niveles == ["Pregrado", "Doctorado"]


def test_un_problema_sin_partes_no_tiene_niveles() -> None:
    assert crear_problema().niveles == []


def _parte_con_solicitante() -> tuple[Parte, Usuario]:
    return Parte.objects.create(problema=crear_problema(), titulo="Parte"), crear_usuario()


def test_una_solicitud_nueva_queda_pendiente() -> None:
    parte, solicitante = _parte_con_solicitante()
    solicitud = crear_solicitud(parte, solicitante)
    assert solicitud.estado == "pendiente"
    assert solicitud.segundo_nombre == ""
    assert str(solicitud) == "Mi tesis"


def test_la_base_rechaza_un_estado_de_solicitud_inventado() -> None:
    parte, solicitante = _parte_con_solicitante()
    with pytest.raises(IntegrityError, match="solicitud_estado_valido"), transaction.atomic():
        crear_solicitud(parte, solicitante, estado="inventado")


def test_la_base_rechaza_dos_tesis_aceptadas_en_una_parte() -> None:
    parte, solicitante = _parte_con_solicitante()
    crear_solicitud(parte, solicitante, estado="aceptada")
    otro = crear_usuario("otro@ejemplo.cu")
    with (
        pytest.raises(IntegrityError, match="solicitud_una_aceptada_por_parte"),
        transaction.atomic(),
    ):
        crear_solicitud(parte, otro, estado="aceptada")


def test_la_base_admite_una_aceptada_junto_a_otras_decididas_o_pendientes() -> None:
    parte, solicitante = _parte_con_solicitante()
    crear_solicitud(parte, solicitante, estado="aceptada")
    crear_solicitud(parte, crear_usuario("a@ejemplo.cu"), estado="rechazada")
    crear_solicitud(parte, crear_usuario("b@ejemplo.cu"), estado="pendiente")
    assert Solicitud.objects.filter(parte=parte).count() == 3


def test_la_base_rechaza_dos_pendientes_de_la_misma_persona_en_una_parte() -> None:
    parte, solicitante = _parte_con_solicitante()
    crear_solicitud(parte, solicitante)
    with (
        pytest.raises(IntegrityError, match="solicitud_una_pendiente_por_persona"),
        transaction.atomic(),
    ):
        crear_solicitud(parte, solicitante)


def test_quien_fue_rechazado_puede_volver_a_solicitar_la_parte() -> None:
    parte, solicitante = _parte_con_solicitante()
    crear_solicitud(parte, solicitante, estado="rechazada")
    crear_solicitud(parte, solicitante)
    assert Solicitud.objects.filter(parte=parte).count() == 2


def test_una_parte_con_solicitudes_no_se_borra_de_la_base() -> None:
    parte, solicitante = _parte_con_solicitante()
    crear_solicitud(parte, solicitante)
    with pytest.raises(ProtectedError):
        parte.delete()


def test_una_cuenta_con_solicitudes_no_se_borra() -> None:
    parte, solicitante = _parte_con_solicitante()
    crear_solicitud(parte, solicitante)
    with pytest.raises(ProtectedError):
        solicitante.delete()
