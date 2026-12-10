"""Decisiones de revisión: lo que cambia, lo que se rechaza sin rastro, permisos y avisos."""

from collections.abc import Callable
from typing import Any

import pytest
from django.core import mail
from django.core.exceptions import PermissionDenied
from django.http import Http404

from banco.cuentas.models import Institucion, Usuario
from banco.cuentas.roles import Rol
from banco.problemas import servicios_revision as revision
from banco.problemas.flujo import (
    ERROR_APROBAR,
    ERROR_FUSION_INSTITUCION,
    ERROR_FUSION_MISMA,
    ERROR_FUSION_PRINCIPAL,
    ERROR_MOTIVO,
    ERROR_NIVEL,
    ERROR_PARTES,
    ERROR_TEMATICA,
    Estado,
    TransicionInvalida,
)
from banco.problemas.models import Nivel, Parte, Problema
from banco.problemas.servicios_partes import FilaParte
from banco.problemas.validadores import ERROR_PROYECTO, DatoInvalido
from pruebas.problemas.ayudas import (
    asignado_en_estado,
    crear_asignado,
    crear_autor,
    crear_institucion,
    crear_investigador,
    crear_parte,
    crear_proyecto,
    crear_tematica,
)

pytestmark = pytest.mark.django_db
URL = "https://banco.ejemplo.cu/problemas/mis-propuestas/"
ID_INEXISTENTE = 999_999
PUBLICOS = ("disponible", "en_desarrollo", "resuelto")
CERRADOS = ("devuelta", "rechazada", "fusionada")
NO_PENDIENTES = (*PUBLICOS, *CERRADOS)


def investigador(institucion: Institucion | None = None) -> Usuario:
    return crear_investigador(institucion)


def datos_revision(**cambios: Any) -> dict[str, Any]:
    datos: dict[str, Any] = {
        "titulo": "Título revisado con ñ",
        "descripcion": "Descripción revisada",
        "justificacion": "Impacto revisado",
        "palabras_clave": "revisión, años",
        "entidad_beneficiaria": "Ministerio",
        "proyecto": None,
        "tematicas": [crear_tematica()],
    }
    return {**datos, **cambios}


def parte_nueva(**cambios: Any) -> FilaParte:
    datos: dict[str, Any] = {"titulo": "Una parte", "nivel": Nivel.DOCTORADO.value}
    return FilaParte(id=None, **{**datos, **cambios})


def acciones(problema_id: int, revisor: Usuario) -> list[Callable[[], Any]]:
    return [
        lambda: revision.editar(problema_id, revisor, datos_revision()),
        lambda: revision.aprobar(problema_id, revisor, URL),
        lambda: revision.editar_y_aprobar(problema_id, revisor, datos_revision(), URL),
        lambda: revision.devolver(problema_id, revisor, "Falta contexto", URL),
        lambda: revision.rechazar(problema_id, revisor, "Duplicado", URL),
        lambda: revision.cambiar_seguimiento(problema_id, revisor, "en_desarrollo", URL),
    ]


# --- permisos ---


@pytest.mark.parametrize("indice", range(6))
def test_investigador_de_otra_institucion_no_decide(indice: int) -> None:
    problema = crear_asignado(crear_autor())
    ajeno = investigador(crear_institucion("Otra universidad"))
    with pytest.raises(PermissionDenied):
        acciones(problema.pk, ajeno)[indice]()
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE
    assert problema.titulo == "Detección de años atípicos"


@pytest.mark.parametrize("indice", range(6))
def test_miembro_no_decide_ni_en_su_propuesta(indice: int) -> None:
    autor = crear_autor(institucion=crear_institucion())
    problema = crear_asignado(autor)
    with pytest.raises(PermissionDenied):
        acciones(problema.pk, autor)[indice]()
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE


@pytest.mark.parametrize("indice", range(6))
def test_un_problema_inexistente_responde_404(indice: int) -> None:
    with pytest.raises(Http404):
        acciones(ID_INEXISTENTE, investigador())[indice]()


def test_admin_decide_en_cualquier_institucion() -> None:
    problema = crear_asignado(crear_autor())
    admin = crear_autor(
        "admin@ejemplo.cu", rol=Rol.ADMIN, institucion=crear_institucion("Otra universidad")
    )
    assert revision.rechazar(problema.pk, admin, "Duplicado", URL).estado == Estado.RECHAZADA


# --- editar ---


def test_editar_guarda_lo_revisable_y_respeta_lo_del_autor() -> None:
    autor = crear_autor()
    problema = crear_asignado(autor, anonimo=True)
    tematica = crear_tematica("Redes", "redes")
    proyecto = crear_proyecto(problema.institucion)
    revision.editar(
        problema.pk,
        investigador(),
        datos_revision(proyecto=proyecto, tematicas=[tematica]),
        [parte_nueva()],
    )
    problema.refresh_from_db()
    assert problema.titulo == "Título revisado con ñ"
    assert problema.descripcion == "Descripción revisada"
    assert problema.justificacion == "Impacto revisado"
    assert problema.palabras_clave == "revisión, años"
    assert problema.entidad_beneficiaria == "Ministerio"
    assert problema.niveles == ["Doctorado"]
    assert problema.proyecto == proyecto
    assert list(problema.tematicas.all()) == [tematica]
    assert problema.autor == autor
    assert problema.anonimo is True
    assert problema.estado == Estado.PENDIENTE


def test_editar_reemplaza_las_tematicas() -> None:
    problema = crear_asignado(crear_autor())
    problema.tematicas.add(crear_tematica("Vieja", "vieja"))
    nueva = crear_tematica("Nueva", "nueva")
    revision.editar(problema.pk, investigador(), datos_revision(tematicas=[nueva]))
    assert list(problema.tematicas.all()) == [nueva]


def test_editar_una_pendiente_sin_clasificar_pasa() -> None:
    problema = crear_asignado(crear_autor())
    revision.editar(problema.pk, investigador(), datos_revision(tematicas=[]))
    problema.refresh_from_db()
    assert not problema.partes.exists()
    assert problema.titulo == "Título revisado con ñ"


@pytest.mark.parametrize("estado", PUBLICOS)
def test_editar_lo_publicado_sin_tematicas_falla_y_no_cambia(estado: str) -> None:
    problema = asignado_en_estado(crear_autor(), estado)
    with pytest.raises(TransicionInvalida) as error:
        revision.editar(problema.pk, investigador(), datos_revision(tematicas=[]))
    assert str(error.value) == ERROR_TEMATICA
    problema.refresh_from_db()
    assert problema.titulo == "Detección de años atípicos"
    assert problema.tematicas.count() == 1


@pytest.mark.parametrize("estado", CERRADOS)
def test_editar_lo_cerrado_falla(estado: str) -> None:
    problema = asignado_en_estado(crear_autor(), estado)
    with pytest.raises(TransicionInvalida):
        revision.editar(problema.pk, investigador(), datos_revision())
    problema.refresh_from_db()
    assert problema.titulo == "Detección de años atípicos"


def test_editar_con_proyecto_de_otra_institucion_falla_y_no_cambia() -> None:
    problema = crear_asignado(crear_autor())
    ajeno = crear_proyecto(crear_institucion("Otra universidad"))
    with pytest.raises(DatoInvalido) as error:
        revision.editar(problema.pk, investigador(), datos_revision(proyecto=ajeno))
    assert str(error.value) == ERROR_PROYECTO
    problema.refresh_from_db()
    assert problema.proyecto is None
    assert problema.titulo == "Detección de años atípicos"


def test_editar_no_avisa_a_nadie(django_capture_on_commit_callbacks: Callable[..., Any]) -> None:
    problema = crear_asignado(crear_autor())
    with django_capture_on_commit_callbacks(execute=True):
        revision.editar(problema.pk, investigador(), datos_revision())
    assert mail.outbox == []


# --- aprobar ---


def test_aprobar_publica_anota_al_responsable_y_avisa(
    django_capture_on_commit_callbacks: Callable[..., Any],
) -> None:
    autor = crear_autor()
    problema = crear_asignado(autor, nivel=Nivel.MAESTRIA)
    problema.tematicas.add(crear_tematica())
    revisor = investigador()
    with django_capture_on_commit_callbacks(execute=True):
        revision.aprobar(problema.pk, revisor, URL)
    problema.refresh_from_db()
    assert problema.estado == Estado.DISPONIBLE
    assert problema.responsable == revisor
    assert [correo.to for correo in mail.outbox] == [[autor.email]]
    assert URL in mail.outbox[0].body


def test_aprobar_sin_partes_falla() -> None:
    problema = crear_asignado(crear_autor())
    problema.tematicas.add(crear_tematica())
    with pytest.raises(TransicionInvalida) as error:
        revision.aprobar(problema.pk, investigador(), URL)
    assert str(error.value) == ERROR_PARTES


def test_aprobar_sin_tematicas_falla_sin_avisar(
    django_capture_on_commit_callbacks: Callable[..., Any],
) -> None:
    problema = crear_asignado(crear_autor(), nivel=Nivel.MAESTRIA)
    with (
        django_capture_on_commit_callbacks(execute=True) as avisos,
        pytest.raises(TransicionInvalida) as error,
    ):
        revision.aprobar(problema.pk, investigador(), URL)
    assert str(error.value) == ERROR_TEMATICA
    assert avisos == []
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE
    assert problema.responsable is None


@pytest.mark.parametrize("estado", NO_PENDIENTES)
def test_aprobar_lo_que_no_esta_pendiente_falla(estado: str) -> None:
    problema = asignado_en_estado(crear_autor(), estado, nivel=Nivel.MAESTRIA)
    problema.tematicas.add(crear_tematica())
    with pytest.raises(TransicionInvalida):
        revision.aprobar(problema.pk, investigador(), URL)
    problema.refresh_from_db()
    assert problema.estado == estado


def test_editar_y_aprobar_clasifica_y_publica(
    django_capture_on_commit_callbacks: Callable[..., Any],
) -> None:
    autor = crear_autor()
    problema = crear_asignado(autor)
    revisor = investigador()
    with django_capture_on_commit_callbacks(execute=True):
        revision.editar_y_aprobar(problema.pk, revisor, datos_revision(), URL, [parte_nueva()])
    problema.refresh_from_db()
    assert problema.estado == Estado.DISPONIBLE
    assert problema.niveles == ["Doctorado"]
    assert problema.tematicas.count() == 1
    assert problema.responsable == revisor
    assert len(mail.outbox) == 1


def test_editar_y_aprobar_algo_en_desarrollo_falla_y_no_guarda_la_edicion() -> None:
    problema = asignado_en_estado(crear_autor(), "en_desarrollo")
    with pytest.raises(TransicionInvalida) as error:
        revision.editar_y_aprobar(problema.pk, investigador(), datos_revision(), URL)
    assert str(error.value) == ERROR_APROBAR
    problema.refresh_from_db()
    assert problema.estado == Estado.EN_DESARROLLO
    assert problema.titulo == "Detección de años atípicos"
    assert problema.responsable is None


def test_editar_y_aprobar_sin_tematicas_no_guarda_la_edicion() -> None:
    problema = crear_asignado(crear_autor())
    with pytest.raises(TransicionInvalida) as error:
        revision.editar_y_aprobar(
            problema.pk, investigador(), datos_revision(tematicas=[]), URL, [parte_nueva()]
        )
    assert str(error.value) == ERROR_TEMATICA
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE
    assert problema.titulo == "Detección de años atípicos"
    assert not problema.partes.exists()


@pytest.mark.parametrize(
    ("partes", "error"),
    [([], ERROR_PARTES), ([parte_nueva(nivel="")], ERROR_NIVEL)],
)
def test_editar_y_aprobar_con_partes_incompletas_no_guarda_nada(
    partes: list[FilaParte], error: str
) -> None:
    problema = crear_asignado(crear_autor())
    with pytest.raises(TransicionInvalida) as excepcion:
        revision.editar_y_aprobar(problema.pk, investigador(), datos_revision(), URL, partes)
    assert str(excepcion.value) == error
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE
    assert problema.titulo == "Detección de años atípicos"
    assert not problema.partes.exists()


def test_aprobar_cuenta_las_partes_guardadas_ahora_no_las_precargadas() -> None:
    problema = crear_asignado(crear_autor())
    parte = crear_parte(problema, nivel="")
    # El revisor completa el nivel en la misma petición con la que aprueba.
    revision.editar_y_aprobar(
        problema.pk,
        investigador(),
        datos_revision(),
        URL,
        [FilaParte(id=parte.pk, titulo=parte.titulo, nivel=Nivel.PREGRADO)],
    )
    problema.refresh_from_db()
    assert problema.estado == Estado.DISPONIBLE


# --- partes al editar ---


def test_editar_corrige_borra_y_anade_partes() -> None:
    problema = crear_asignado(crear_autor())
    vieja = crear_parte(problema, titulo="Vieja", nivel=Nivel.PREGRADO)
    sobrante = crear_parte(problema, titulo="Sobra")
    revision.editar(
        problema.pk,
        investigador(),
        datos_revision(),
        [
            FilaParte(id=vieja.pk, titulo="Corregida", nivel=Nivel.MAESTRIA),
            FilaParte(id=sobrante.pk, borrar=True),
            parte_nueva(titulo="Añadida"),
        ],
    )
    assert [(p.titulo, p.nivel) for p in problema.partes.all()] == [
        ("Corregida", "maestria"),
        ("Añadida", "doctorado"),
    ]


def test_editar_sin_filas_de_partes_no_toca_las_que_hay() -> None:
    problema = crear_asignado(crear_autor())
    crear_parte(problema, titulo="Intacta")
    revision.editar(problema.pk, investigador(), datos_revision())
    assert [p.titulo for p in problema.partes.all()] == ["Intacta"]


def test_editar_no_borra_una_parte_con_tesis_y_no_guarda_nada() -> None:
    problema = asignado_en_estado(crear_autor(), "en_desarrollo")
    parte = problema.partes.get()
    Parte.objects.filter(pk=parte.pk).update(estado="en_desarrollo")
    with pytest.raises(TransicionInvalida):
        revision.editar(
            problema.pk,
            investigador(),
            datos_revision(),
            [FilaParte(id=parte.pk, borrar=True)],
        )
    problema.refresh_from_db()
    assert problema.titulo == "Detección de años atípicos"
    assert problema.partes.count() == 1


@pytest.mark.parametrize("estado", PUBLICOS)
def test_lo_publicado_no_se_queda_sin_partes_y_conserva_las_que_tenia(estado: str) -> None:
    problema = asignado_en_estado(crear_autor(), estado)
    parte = problema.partes.get()
    with pytest.raises(TransicionInvalida) as error:
        revision.editar(
            problema.pk, investigador(), datos_revision(), [FilaParte(id=parte.pk, borrar=True)]
        )
    assert str(error.value) == ERROR_PARTES
    assert problema.partes.count() == 1


# --- devolver y rechazar ---


@pytest.mark.parametrize(
    ("decidir", "destino"),
    [(revision.devolver, Estado.DEVUELTA), (revision.rechazar, Estado.RECHAZADA)],
)
def test_devolver_o_rechazar_guarda_el_motivo_limpio_y_avisa(
    decidir: Callable[..., Problema],
    destino: Estado,
    django_capture_on_commit_callbacks: Callable[..., Any],
) -> None:
    autor = crear_autor()
    problema = crear_asignado(autor)
    with django_capture_on_commit_callbacks(execute=True):
        decidir(problema.pk, investigador(), "  Falta el año de los datos \n", URL)
    problema.refresh_from_db()
    assert problema.estado == destino
    assert problema.motivo == "Falta el año de los datos"
    assert [correo.to for correo in mail.outbox] == [[autor.email]]
    assert "Motivo: Falta el año de los datos" in mail.outbox[0].body


@pytest.mark.parametrize("decidir", [revision.devolver, revision.rechazar])
@pytest.mark.parametrize("motivo", ["", "   ", "\n\t"])
def test_devolver_o_rechazar_sin_motivo_falla(decidir: Callable[..., Any], motivo: str) -> None:
    problema = crear_asignado(crear_autor())
    with pytest.raises(TransicionInvalida) as error:
        decidir(problema.pk, investigador(), motivo, URL)
    assert str(error.value) == ERROR_MOTIVO
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE


@pytest.mark.parametrize("decidir", [revision.devolver, revision.rechazar])
@pytest.mark.parametrize("estado", NO_PENDIENTES)
def test_devolver_o_rechazar_lo_no_pendiente_falla(
    decidir: Callable[..., Any], estado: str
) -> None:
    problema = asignado_en_estado(crear_autor(), estado)
    with pytest.raises(TransicionInvalida):
        decidir(problema.pk, investigador(), "Motivo nuevo", URL)
    problema.refresh_from_db()
    assert problema.estado == estado
    assert problema.motivo != "Motivo nuevo"


# --- fusionar ---


def test_fusionar_cierra_enlaza_y_avisa_solo_a_su_autor(
    django_capture_on_commit_callbacks: Callable[..., Any],
) -> None:
    autor = crear_autor()
    problema = crear_asignado(autor)
    principal = crear_asignado(crear_autor("berta@ejemplo.cu"))
    with django_capture_on_commit_callbacks(execute=True):
        resultado = revision.fusionar(problema.pk, principal.pk, investigador(), URL)
    assert resultado.pk == problema.pk
    problema.refresh_from_db()
    principal.refresh_from_db()
    assert problema.estado == Estado.FUSIONADA
    assert problema.fusionado_en == principal
    assert problema.autor == autor
    assert principal.estado == Estado.PENDIENTE
    assert principal.fusionado_en is None
    assert [correo.to for correo in mail.outbox] == [[autor.email]]


@pytest.mark.parametrize("estado", ["pendiente", *PUBLICOS])
def test_fusionar_en_una_principal_abierta_pasa(estado: str) -> None:
    problema = crear_asignado(crear_autor())
    principal = asignado_en_estado(crear_autor("berta@ejemplo.cu"), estado)
    revision.fusionar(problema.pk, principal.pk, investigador(), URL)
    problema.refresh_from_db()
    assert problema.fusionado_en == principal


def test_fusionar_una_principal_mueve_lo_que_colgaba_de_ella() -> None:
    intermedia = crear_asignado(crear_autor())
    colgada = crear_asignado(crear_autor("carla@ejemplo.cu"))
    final = crear_asignado(crear_autor("berta@ejemplo.cu"))
    revisor = investigador()
    revision.fusionar(colgada.pk, intermedia.pk, revisor, URL)
    revision.fusionar(intermedia.pk, final.pk, revisor, URL)
    colgada.refresh_from_db()
    intermedia.refresh_from_db()
    assert colgada.fusionado_en == final
    assert intermedia.fusionado_en == final
    assert set(final.fusionados.all()) == {colgada, intermedia}


def test_fusionar_consigo_misma_falla() -> None:
    problema = crear_asignado(crear_autor())
    with pytest.raises(TransicionInvalida) as error:
        revision.fusionar(problema.pk, problema.pk, investigador(), URL)
    assert str(error.value) == ERROR_FUSION_MISMA
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE


def test_admin_no_fusiona_entre_instituciones() -> None:
    problema = crear_asignado(crear_autor())
    otra = crear_institucion("Otra universidad")
    principal = crear_asignado(crear_autor("berta@ejemplo.cu"), institucion=otra)
    admin = crear_autor("admin@ejemplo.cu", rol=Rol.ADMIN)
    with pytest.raises(TransicionInvalida) as error:
        revision.fusionar(problema.pk, principal.pk, admin, URL)
    assert str(error.value) == ERROR_FUSION_INSTITUCION


@pytest.mark.parametrize("estado", CERRADOS)
def test_fusionar_en_una_principal_cerrada_falla(estado: str) -> None:
    problema = crear_asignado(crear_autor())
    principal = asignado_en_estado(crear_autor("berta@ejemplo.cu"), estado)
    with pytest.raises(TransicionInvalida) as error:
        revision.fusionar(problema.pk, principal.pk, investigador(), URL)
    assert str(error.value) == ERROR_FUSION_PRINCIPAL
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE


@pytest.mark.parametrize("estado", NO_PENDIENTES)
def test_fusionar_lo_que_no_esta_pendiente_falla_sin_mover_nada(estado: str) -> None:
    problema = asignado_en_estado(crear_autor(), estado)
    colgada = asignado_en_estado(crear_autor("carla@ejemplo.cu"), "fusionada")
    Problema.objects.filter(pk=colgada.pk).update(fusionado_en=problema)
    principal = crear_asignado(crear_autor("berta@ejemplo.cu"))
    with pytest.raises(TransicionInvalida):
        revision.fusionar(problema.pk, principal.pk, investigador(), URL)
    colgada.refresh_from_db()
    assert colgada.fusionado_en == problema


def test_investigador_no_fusiona_hacia_una_principal_ajena() -> None:
    problema = crear_asignado(crear_autor())
    otra = crear_institucion("Otra universidad")
    principal = crear_asignado(crear_autor("berta@ejemplo.cu"), institucion=otra)
    with pytest.raises(PermissionDenied):
        revision.fusionar(problema.pk, principal.pk, investigador(), URL)
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE


def test_investigador_no_fusiona_una_propuesta_ajena() -> None:
    otra = crear_institucion("Otra universidad")
    problema = crear_asignado(crear_autor(), institucion=otra)
    principal = crear_asignado(crear_autor("berta@ejemplo.cu"))
    with pytest.raises(PermissionDenied):
        revision.fusionar(problema.pk, principal.pk, investigador(), URL)


def test_fusionar_con_una_principal_inexistente_responde_404() -> None:
    problema = crear_asignado(crear_autor())
    with pytest.raises(Http404):
        revision.fusionar(problema.pk, ID_INEXISTENTE, investigador(), URL)


def test_fusionar_una_propuesta_inexistente_responde_404() -> None:
    principal = crear_asignado(crear_autor())
    with pytest.raises(Http404):
        revision.fusionar(ID_INEXISTENTE, principal.pk, investigador(), URL)


# --- seguimiento ---


@pytest.mark.parametrize(
    ("origen", "destino"),
    [
        ("disponible", "en_desarrollo"),
        ("en_desarrollo", "disponible"),
        ("en_desarrollo", "resuelto"),
        ("resuelto", "en_desarrollo"),
    ],
)
def test_seguimiento_permitido_cambia_y_avisa(
    origen: str, destino: str, django_capture_on_commit_callbacks: Callable[..., Any]
) -> None:
    autor = crear_autor()
    problema = asignado_en_estado(autor, origen)
    with django_capture_on_commit_callbacks(execute=True):
        revision.cambiar_seguimiento(problema.pk, investigador(), destino, URL)
    problema.refresh_from_db()
    assert problema.estado == destino
    assert [correo.to for correo in mail.outbox] == [[autor.email]]


def test_seguimiento_no_sirve_para_aprobar_una_pendiente() -> None:
    problema = crear_asignado(crear_autor(), nivel=Nivel.MAESTRIA)
    problema.tematicas.add(crear_tematica())
    with pytest.raises(TransicionInvalida) as error:
        revision.cambiar_seguimiento(problema.pk, investigador(), "disponible", URL)
    assert str(error.value) == "Un problema «Pendiente» no admite ese cambio de seguimiento."
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE


@pytest.mark.parametrize("destino", ["resuelto", "pendiente", "rechazada", "inventado"])
def test_seguimiento_a_un_destino_no_permitido_falla(destino: str) -> None:
    problema = asignado_en_estado(crear_autor(), "disponible")
    with pytest.raises(TransicionInvalida):
        revision.cambiar_seguimiento(problema.pk, investigador(), destino, URL)
    problema.refresh_from_db()
    assert problema.estado == Estado.DISPONIBLE


def test_seguimiento_exige_que_siga_clasificado() -> None:
    problema = asignado_en_estado(crear_autor(), "disponible")
    problema.tematicas.clear()
    with pytest.raises(TransicionInvalida) as error:
        revision.cambiar_seguimiento(problema.pk, investigador(), "en_desarrollo", URL)
    assert str(error.value) == ERROR_TEMATICA
    problema.refresh_from_db()
    assert problema.estado == Estado.DISPONIBLE
