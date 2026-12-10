"""Estados y transiciones, contrastados con la tabla del plan escrita a mano."""

from datetime import UTC, datetime, timedelta
from itertools import product
from typing import Any

import pytest

from banco.problemas.flujo import (
    ERROR_APROBAR,
    ERROR_BORRAR_CON_SOLICITUDES,
    ERROR_BORRAR_PARTE,
    ERROR_FUSION_INSTITUCION,
    ERROR_FUSION_MISMA,
    ERROR_FUSION_PRINCIPAL,
    ERROR_MOTIVO,
    ERROR_NIVEL,
    ERROR_NO_EN_DESARROLLO,
    ERROR_PARTE_OCUPADA,
    ERROR_PARTES,
    ERROR_RESOLVER_NO_PUBLICO,
    ERROR_SOLICITAR_NO_PUBLICO,
    ERROR_SOLICITUD_DECIDIDA,
    ERROR_TEMATICA,
    ESTADOS_ABIERTOS,
    ESTADOS_PUBLICOS,
    ETIQUETAS_ESTADO_PARTE,
    ETIQUETAS_ESTADO_SOLICITUD,
    PLAZO_REVISION_DIAS,
    SITUACION_PARA_EL_AUTOR,
    Estado,
    EstadoParte,
    EstadoSolicitud,
    TransicionInvalida,
    esta_atrasada,
    estado_por_partes,
    puede_transitar,
    validar_aprobacion,
    validar_asignacion,
    validar_borrado_parte,
    validar_clasificacion,
    validar_decision_solicitud,
    validar_edicion,
    validar_fusion,
    validar_parte_en_desarrollo,
    validar_resolucion,
    validar_solicitud,
    validar_transicion,
)

TODOS = (
    "pendiente",
    "disponible",
    "devuelta",
    "rechazada",
    "fusionada",
    "en_desarrollo",
    "resuelto",
)
PERMITIDAS = {
    ("pendiente", "disponible"),
    ("pendiente", "devuelta"),
    ("pendiente", "rechazada"),
    ("pendiente", "fusionada"),
    ("devuelta", "pendiente"),
    ("disponible", "en_desarrollo"),
    ("en_desarrollo", "disponible"),
    ("en_desarrollo", "resuelto"),
    ("resuelto", "en_desarrollo"),
}
DATOS_COMPLETOS: dict[str, Any] = {
    "motivo": "Falta contexto",
    "niveles": ["maestria"],
    "num_tematicas": 1,
}


def test_los_estados_son_los_del_plan() -> None:
    assert {e.value for e in Estado} == set(TODOS)


def test_cada_estado_tiene_su_texto_para_el_autor() -> None:
    assert set(SITUACION_PARA_EL_AUTOR) == set(TODOS)
    assert all(texto.strip().endswith(".") for texto in SITUACION_PARA_EL_AUTOR.values())
    assert len(set(SITUACION_PARA_EL_AUTOR.values())) == len(TODOS)


def test_solo_son_publicos_los_aprobados() -> None:
    assert {e.value for e in ESTADOS_PUBLICOS} == {"disponible", "en_desarrollo", "resuelto"}


@pytest.mark.parametrize(("origen", "destino"), list(product(TODOS, TODOS)))
def test_cada_par_de_estados_cumple_la_tabla(origen: str, destino: str) -> None:
    # Con texto plano, como llega de la base de datos.
    assert puede_transitar(origen, destino) is ((origen, destino) in PERMITIDAS)


@pytest.mark.parametrize(("origen", "destino"), sorted(PERMITIDAS))
def test_transicion_permitida_con_datos_completos_pasa(origen: str, destino: str) -> None:
    validar_transicion(origen, destino, **DATOS_COMPLETOS)


@pytest.mark.parametrize(("origen", "destino"), sorted(set(product(TODOS, TODOS)) - PERMITIDAS))
def test_transicion_no_permitida_falla_aunque_traiga_datos(origen: str, destino: str) -> None:
    with pytest.raises(TransicionInvalida):
        validar_transicion(origen, destino, **DATOS_COMPLETOS)


def test_error_de_transicion_nombra_los_estados_en_espanol() -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_transicion("rechazada", "en_desarrollo")
    assert str(error.value) == "Un problema «Rechazada» no puede pasar a «En desarrollo»."


def test_estado_desconocido_falla_y_se_nombra_tal_cual() -> None:
    assert not puede_transitar("inventado", "pendiente")
    with pytest.raises(TransicionInvalida) as error:
        validar_transicion("inventado", "otro")
    assert str(error.value) == "Un problema «inventado» no puede pasar a «otro»."


@pytest.mark.parametrize("destino", ["devuelta", "rechazada"])
@pytest.mark.parametrize("motivo", ["", "   ", "\n\t"])
def test_devolver_o_rechazar_sin_motivo_falla(destino: str, motivo: str) -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_transicion("pendiente", destino, motivo=motivo)
    assert str(error.value) == ERROR_MOTIVO


@pytest.mark.parametrize("destino", ["devuelta", "rechazada"])
def test_devolver_o_rechazar_con_motivo_no_exige_nivel_ni_tematica(destino: str) -> None:
    validar_transicion("pendiente", destino, motivo="Año de datos incorrecto")


def test_fusionar_no_exige_motivo_ni_clasificacion() -> None:
    validar_transicion("pendiente", "fusionada")


def test_corregir_una_devuelta_no_exige_datos() -> None:
    validar_transicion("devuelta", "pendiente")


def test_aprobar_sin_partes_falla() -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_transicion("pendiente", "disponible", niveles=[], num_tematicas=1)
    assert str(error.value) == ERROR_PARTES


def test_aprobar_con_una_parte_sin_nivel_falla() -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_transicion("pendiente", "disponible", niveles=[""], num_tematicas=1)
    assert str(error.value) == ERROR_NIVEL


def test_aprobar_con_una_parte_sin_nivel_entre_varias_falla() -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_transicion(
            "pendiente", "disponible", niveles=["pregrado", "", "doctorado"], num_tematicas=1
        )
    assert str(error.value) == ERROR_NIVEL


def test_aprobar_con_partes_de_varios_niveles_pasa() -> None:
    validar_transicion(
        "pendiente", "disponible", niveles=["pregrado", "doctorado"], num_tematicas=1
    )


def test_aprobar_sin_tematicas_falla() -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_transicion("pendiente", "disponible", niveles=["doctorado"], num_tematicas=0)
    assert str(error.value) == ERROR_TEMATICA


def test_aprobar_con_una_tematica_justa_pasa() -> None:
    validar_transicion("pendiente", "disponible", niveles=["pregrado"], num_tematicas=1)


@pytest.mark.parametrize(
    ("origen", "destino"),
    [("disponible", "en_desarrollo"), ("en_desarrollo", "resuelto"), ("resuelto", "en_desarrollo")],
)
def test_todo_paso_a_publico_exige_clasificacion(origen: str, destino: str) -> None:
    with pytest.raises(TransicionInvalida) as sin_partes:
        validar_transicion(origen, destino, num_tematicas=1)
    assert str(sin_partes.value) == ERROR_PARTES
    with pytest.raises(TransicionInvalida) as sin_tematica:
        validar_transicion(origen, destino, niveles=["maestria"])
    assert str(sin_tematica.value) == ERROR_TEMATICA


def test_los_estados_abiertos_son_pendiente_y_los_publicos() -> None:
    assert {e.value for e in ESTADOS_ABIERTOS} == {
        "pendiente",
        "disponible",
        "en_desarrollo",
        "resuelto",
    }


def test_clasificacion_con_nivel_y_una_tematica_pasa() -> None:
    validar_clasificacion(["pregrado"], 1)


def test_clasificacion_sin_partes_falla() -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_clasificacion([], 1)
    assert str(error.value) == ERROR_PARTES


def test_clasificacion_con_una_parte_sin_nivel_falla() -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_clasificacion([""], 1)
    assert str(error.value) == ERROR_NIVEL


def test_clasificacion_con_un_nivel_vacio_entre_varios_falla() -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_clasificacion(["pregrado", ""], 1)
    assert str(error.value) == ERROR_NIVEL


def test_sin_partes_se_avisa_antes_que_de_la_tematica() -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_clasificacion([], 0)
    assert str(error.value) == ERROR_PARTES


def test_clasificacion_sin_tematicas_falla() -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_clasificacion(["pregrado"], 0)
    assert str(error.value) == ERROR_TEMATICA


def test_aprobar_una_pendiente_clasificada_pasa() -> None:
    validar_aprobacion("pendiente", ["maestria"], 1)


@pytest.mark.parametrize("estado", [e for e in TODOS if e != "pendiente"])
def test_solo_se_aprueba_lo_pendiente(estado: str) -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_aprobacion(estado, ["maestria"], 1)
    assert str(error.value) == ERROR_APROBAR


def test_aprobar_una_pendiente_exige_partes_con_nivel_y_tematica() -> None:
    with pytest.raises(TransicionInvalida) as sin_partes:
        validar_aprobacion("pendiente", [], 1)
    assert str(sin_partes.value) == ERROR_PARTES
    with pytest.raises(TransicionInvalida) as sin_nivel:
        validar_aprobacion("pendiente", [""], 1)
    assert str(sin_nivel.value) == ERROR_NIVEL
    with pytest.raises(TransicionInvalida) as sin_tematica:
        validar_aprobacion("pendiente", ["maestria"], 0)
    assert str(sin_tematica.value) == ERROR_TEMATICA


def test_editar_una_pendiente_no_exige_clasificacion() -> None:
    validar_edicion("pendiente", [], 0)


@pytest.mark.parametrize("estado", ["disponible", "en_desarrollo", "resuelto"])
def test_editar_lo_publicado_con_clasificacion_pasa(estado: str) -> None:
    validar_edicion(estado, ["maestria"], 1)


@pytest.mark.parametrize("estado", ["disponible", "en_desarrollo", "resuelto"])
def test_editar_lo_publicado_sin_nivel_falla(estado: str) -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_edicion(estado, [""], 1)
    assert str(error.value) == ERROR_NIVEL


@pytest.mark.parametrize("estado", ["disponible", "en_desarrollo", "resuelto"])
def test_editar_lo_publicado_sin_partes_falla(estado: str) -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_edicion(estado, [], 1)
    assert str(error.value) == ERROR_PARTES


@pytest.mark.parametrize("estado", ["disponible", "en_desarrollo", "resuelto"])
def test_editar_lo_publicado_sin_tematicas_falla(estado: str) -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_edicion(estado, ["maestria"], 0)
    assert str(error.value) == ERROR_TEMATICA


@pytest.mark.parametrize(
    ("estado", "etiqueta"),
    [("devuelta", "Devuelta"), ("rechazada", "Rechazada"), ("fusionada", "Fusionada")],
)
def test_editar_lo_cerrado_falla_y_nombra_el_estado(estado: str, etiqueta: str) -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_edicion(estado, "maestria", 1)
    assert str(error.value) == f"Un problema «{etiqueta}» ya no se puede editar."


def test_editar_un_estado_desconocido_falla_y_lo_nombra_tal_cual() -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_edicion("inventado", "maestria", 1)
    assert str(error.value) == "Un problema «inventado» ya no se puede editar."


@pytest.mark.parametrize("principal", ["pendiente", "disponible", "en_desarrollo", "resuelto"])
def test_fusionar_en_una_principal_abierta_pasa(principal: str) -> None:
    validar_fusion(1, 2, principal, misma_institucion=True)


@pytest.mark.parametrize("principal", ["devuelta", "rechazada", "fusionada"])
def test_fusionar_en_una_principal_cerrada_falla(principal: str) -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_fusion(1, 2, principal, misma_institucion=True)
    assert str(error.value) == ERROR_FUSION_PRINCIPAL


def test_fusionar_consigo_misma_falla_antes_que_lo_demas() -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_fusion(1, 1, "rechazada", misma_institucion=False)
    assert str(error.value) == ERROR_FUSION_MISMA


def test_fusionar_entre_instituciones_falla_antes_que_el_estado() -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_fusion(1, 2, "rechazada", misma_institucion=False)
    assert str(error.value) == ERROR_FUSION_INSTITUCION


@pytest.mark.parametrize(
    ("partes", "esperado"),
    [
        (["libre"], Estado.DISPONIBLE),
        (["libre", "libre", "libre"], Estado.DISPONIBLE),
        (["resuelta"], Estado.RESUELTO),
        (["resuelta", "resuelta"], Estado.RESUELTO),
        (["en_desarrollo"], Estado.EN_DESARROLLO),
        (["libre", "resuelta"], Estado.EN_DESARROLLO),
        (["libre", "en_desarrollo"], Estado.EN_DESARROLLO),
        (["resuelta", "en_desarrollo", "libre"], Estado.EN_DESARROLLO),
        ([], None),
    ],
)
def test_el_estado_del_problema_sale_de_sus_partes(
    partes: list[str], esperado: Estado | None
) -> None:
    assert estado_por_partes(partes) == esperado


def test_el_estado_por_partes_acepta_cualquier_iterable() -> None:
    assert estado_por_partes(iter(["resuelta", "resuelta"])) == Estado.RESUELTO
    assert estado_por_partes(estado for estado in []) is None


@pytest.mark.parametrize(
    ("origen", "partes"),
    [
        (Estado.DISPONIBLE, ["en_desarrollo"]),
        (Estado.DISPONIBLE, ["libre", "resuelta"]),
        (Estado.EN_DESARROLLO, ["libre"]),
        (Estado.EN_DESARROLLO, ["resuelta"]),
        (Estado.RESUELTO, ["resuelta", "libre"]),
        (Estado.RESUELTO, ["resuelta", "en_desarrollo"]),
    ],
)
def test_la_tabla_admite_cada_salto_que_las_partes_pueden_producir(
    origen: Estado, partes: list[str]
) -> None:
    destino = estado_por_partes(partes)
    assert destino is not None
    assert puede_transitar(origen, destino)


@pytest.mark.parametrize(
    "estado", ["pendiente", "devuelta", "disponible", "en_desarrollo", "resuelto"]
)
def test_lo_abierto_o_publicado_se_puede_asignar(estado: str) -> None:
    validar_asignacion(estado)


@pytest.mark.parametrize("estado", ["rechazada", "fusionada", "inventado"])
def test_lo_cerrado_no_se_asigna(estado: str) -> None:
    with pytest.raises(TransicionInvalida, match="no se asigna"):
        validar_asignacion(estado)


ENTRADA = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
PLAZO = timedelta(days=PLAZO_REVISION_DIAS)


def test_el_plazo_de_revision_es_de_quince_dias() -> None:
    assert PLAZO_REVISION_DIAS == 15


def test_justo_al_cumplir_el_plazo_aun_no_esta_atrasada() -> None:
    assert esta_atrasada("pendiente", ENTRADA, ENTRADA + PLAZO) is False


def test_un_segundo_despues_del_plazo_esta_atrasada() -> None:
    assert esta_atrasada("pendiente", ENTRADA, ENTRADA + PLAZO + timedelta(seconds=1)) is True


@pytest.mark.parametrize("estado", ["devuelta", "disponible", "rechazada", "fusionada"])
def test_solo_una_pendiente_se_atrasa(estado: str) -> None:
    assert esta_atrasada(estado, ENTRADA, ENTRADA + PLAZO * 2) is False


def test_cada_estado_de_una_parte_tiene_su_etiqueta() -> None:
    assert set(ETIQUETAS_ESTADO_PARTE) == {"libre", "en_desarrollo", "resuelta"}
    assert {estado.value for estado in EstadoParte} == set(ETIQUETAS_ESTADO_PARTE)


def test_una_parte_libre_se_puede_borrar() -> None:
    validar_borrado_parte("Primera", "libre")


@pytest.mark.parametrize(
    ("estado", "etiqueta"), [("en_desarrollo", "en desarrollo"), ("resuelta", "resuelta")]
)
def test_una_parte_con_tesis_no_se_borra(estado: str, etiqueta: str) -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_borrado_parte("Primera", estado)
    assert str(error.value) == ERROR_BORRAR_PARTE.format(titulo="Primera", estado=etiqueta)


def test_una_parte_libre_con_solicitudes_no_se_borra() -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_borrado_parte("Primera", "libre", 1)
    assert str(error.value) == ERROR_BORRAR_CON_SOLICITUDES.format(titulo="Primera")


def test_una_parte_con_tesis_y_solicitudes_da_el_error_de_su_estado() -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_borrado_parte("Primera", "en_desarrollo", 2)
    assert str(error.value) == ERROR_BORRAR_PARTE.format(titulo="Primera", estado="en desarrollo")


def test_cada_estado_de_una_solicitud_tiene_su_etiqueta() -> None:
    assert set(ETIQUETAS_ESTADO_SOLICITUD) == {"pendiente", "aceptada", "rechazada", "liberada"}
    assert {estado.value for estado in EstadoSolicitud} == set(ETIQUETAS_ESTADO_SOLICITUD)


@pytest.mark.parametrize("estado", sorted(ESTADOS_PUBLICOS))
def test_se_solicita_una_parte_libre_de_un_problema_publicado(estado: str) -> None:
    validar_solicitud(estado, "Primera", "libre")


@pytest.mark.parametrize("estado", sorted(set(TODOS) - ESTADOS_PUBLICOS))
def test_no_se_solicita_una_parte_de_un_problema_sin_publicar(estado: str) -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_solicitud(estado, "Primera", "libre")
    assert str(error.value) == ERROR_SOLICITAR_NO_PUBLICO


@pytest.mark.parametrize(
    ("estado", "etiqueta"), [("en_desarrollo", "en desarrollo"), ("resuelta", "resuelta")]
)
def test_no_se_solicita_una_parte_que_ya_no_esta_libre(estado: str, etiqueta: str) -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_solicitud("disponible", "Primera", estado)
    assert str(error.value) == ERROR_PARTE_OCUPADA.format(titulo="Primera", estado=etiqueta)


def test_se_decide_una_solicitud_pendiente() -> None:
    validar_decision_solicitud("pendiente")


@pytest.mark.parametrize("estado", ["aceptada", "rechazada", "liberada"])
def test_no_se_decide_dos_veces_una_solicitud(estado: str) -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_decision_solicitud(estado)
    assert str(error.value) == ERROR_SOLICITUD_DECIDIDA.format(estado=estado)


@pytest.mark.parametrize("estado", sorted(ESTADOS_PUBLICOS))
def test_se_libera_o_resuelve_una_parte_en_desarrollo_de_un_publicado(estado: str) -> None:
    validar_parte_en_desarrollo(estado, "Primera", "en_desarrollo")


@pytest.mark.parametrize("estado", sorted(set(TODOS) - ESTADOS_PUBLICOS))
def test_no_se_libera_ni_resuelve_en_un_problema_sin_publicar(estado: str) -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_parte_en_desarrollo(estado, "Primera", "en_desarrollo")
    assert str(error.value) == ERROR_RESOLVER_NO_PUBLICO


@pytest.mark.parametrize("estado", ["libre", "resuelta"])
def test_no_se_libera_ni_resuelve_una_parte_que_no_esta_en_desarrollo(estado: str) -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_parte_en_desarrollo("en_desarrollo", "Primera", estado)
    assert str(error.value) == ERROR_NO_EN_DESARROLLO.format(titulo="Primera", estado=estado)


@pytest.mark.parametrize("estado", sorted(ESTADOS_PUBLICOS))
@pytest.mark.parametrize("estado_parte", ["en_desarrollo", "resuelta"])
def test_se_resuelve_lo_que_esta_en_curso_o_resuelto_sin_constancia(
    estado: str, estado_parte: str
) -> None:
    validar_resolucion(estado, "Primera", estado_parte, tiene_constancia=False)


@pytest.mark.parametrize(
    ("estado_parte", "tiene_constancia"), [("resuelta", True), ("libre", False)]
)
def test_no_se_resuelve_lo_libre_ni_lo_que_ya_tiene_constancia(
    estado_parte: str, tiene_constancia: bool
) -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_resolucion(
            "en_desarrollo", "Primera", estado_parte, tiene_constancia=tiene_constancia
        )
    assert str(error.value) == ERROR_NO_EN_DESARROLLO.format(titulo="Primera", estado=estado_parte)


@pytest.mark.parametrize("estado", sorted(set(TODOS) - ESTADOS_PUBLICOS))
def test_no_se_completa_la_constancia_de_un_problema_sin_publicar(estado: str) -> None:
    with pytest.raises(TransicionInvalida) as error:
        validar_resolucion(estado, "Primera", "resuelta", tiene_constancia=False)
    assert str(error.value) == ERROR_RESOLVER_NO_PUBLICO
