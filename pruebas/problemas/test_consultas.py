"""Propuestas, colas y catálogo: solo lo permitido, en orden y sin consultas de más."""

from collections.abc import Iterable
from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from banco.cuentas.roles import Rol
from banco.problemas.consultas import (
    BANDEJA_INICIAL,
    BANDEJA_SIN_ASIGNAR,
    BANDEJAS,
    autores_publicos,
    bandejas_de,
    candidatas_a_principal,
    catalogo,
    cola_de,
    ficha_de_revision,
    ficha_publica,
    instituciones_del_catalogo,
    propuestas_de,
    proyectos_del_catalogo,
    sin_acentos,
    tareas_de,
    tematicas_del_catalogo,
)
from banco.problemas.consultas_solicitudes import ATRIBUTO_TESIS
from banco.problemas.flujo import Estado
from banco.problemas.models import Problema
from pruebas.problemas.ayudas import (
    crear_admin,
    crear_autor,
    crear_institucion,
    crear_investigador,
    crear_parte,
    crear_problema,
    crear_proyecto,
    crear_tematica,
    en_estado,
)

pytestmark = pytest.mark.django_db


def test_devuelve_solo_las_propuestas_del_autor_mas_nuevas_primero() -> None:
    ana = crear_autor("ana@ejemplo.cu")
    luis = crear_autor("luis@ejemplo.cu")
    primera = crear_problema(ana, titulo="Primera")
    crear_problema(luis, titulo="De Luis")
    segunda = crear_problema(ana, titulo="Segunda")
    assert list(propuestas_de(ana)) == [segunda, primera]


def test_incluye_propuestas_en_cualquier_estado() -> None:
    ana = crear_autor("ana@ejemplo.cu")
    crear_problema(ana, titulo="Pendiente")
    crear_problema(ana, titulo="Devuelta", estado="devuelta", motivo="Falta contexto")
    crear_problema(ana, titulo="Rechazada", estado="rechazada", motivo="Fuera de alcance")
    crear_problema(ana, titulo="Publicada", estado="disponible", nivel="pregrado")
    assert propuestas_de(ana).count() == 4


def test_sin_propuestas_devuelve_vacio() -> None:
    assert list(propuestas_de(crear_autor("ana@ejemplo.cu"))) == []


def test_recorrer_la_lista_no_consulta_por_cada_fila() -> None:
    ana = crear_autor("ana@ejemplo.cu")
    for numero in range(5):
        crear_problema(ana, titulo=f"Problema {numero}")
    with CaptureQueriesContext(connection) as consultas:
        filas = [
            (p.institucion.nombre, list(p.adjuntos.all()), p.niveles) for p in propuestas_de(ana)
        ]
    assert len(filas) == 5
    assert len(consultas) == 3


# --- colas de revisión ---


def test_las_bandejas_cubren_cada_estado_una_sola_vez() -> None:
    estados = [estado for bandeja in BANDEJAS.values() for estado in bandeja.estados]
    assert sorted(estados) == sorted(e.value for e in Estado)
    assert BANDEJA_INICIAL == "pendientes"
    assert BANDEJAS[BANDEJA_INICIAL].estados == ("pendiente",)


@pytest.mark.parametrize(
    ("nombre", "estados"),
    [
        ("pendientes", {"pendiente"}),
        ("devueltas", {"devuelta"}),
        ("publicadas", {"disponible", "en_desarrollo", "resuelto"}),
        ("cerradas", {"rechazada", "fusionada"}),
    ],
)
def test_cada_bandeja_trae_solo_sus_estados(nombre: str, estados: set[str]) -> None:
    autor = crear_autor()
    for estado in Estado:
        en_estado(autor, estado.value)
    admin = crear_autor("admin@ejemplo.cu", rol=Rol.ADMIN)
    assert {problema.estado for problema in cola_de(admin, nombre)} == estados


def test_investigador_solo_ve_en_su_cola_lo_que_le_asignaron() -> None:
    propia = crear_institucion()
    otra = crear_institucion("Otra universidad")
    autor = crear_autor()
    investigador = crear_investigador(propia)
    suya = crear_problema(autor, institucion=propia, asignado=investigador)
    crear_problema(autor, institucion=propia)
    crear_problema(autor, institucion=propia, asignado=crear_admin())
    # Asignada de otra institución, por si cambió de institución después: tampoco la ve.
    crear_problema(autor, institucion=otra, asignado=investigador)
    assert list(cola_de(investigador, BANDEJA_INICIAL)) == [suya]


def test_la_bandeja_sin_asignar_solo_trae_lo_no_repartido_y_en_orden() -> None:
    autor = crear_autor()
    admin = crear_admin()
    primera = crear_problema(autor, titulo="Primera")
    crear_problema(autor, titulo="Repartida", asignado=admin)
    segunda = crear_problema(autor, titulo="Segunda")
    assert list(cola_de(admin, BANDEJA_SIN_ASIGNAR)) == [primera, segunda]


def test_solo_quien_reparte_tiene_la_bandeja_sin_asignar() -> None:
    assert BANDEJA_SIN_ASIGNAR in bandejas_de(crear_admin())
    assert BANDEJA_SIN_ASIGNAR not in bandejas_de(crear_investigador())


def test_las_tareas_cuentan_lo_que_espera_a_cada_quien() -> None:
    autor = crear_autor()
    admin = crear_admin()
    investigador = crear_investigador()
    assert tareas_de(admin) == []
    crear_problema(autor, titulo="Sin repartir")
    crear_problema(autor, titulo="Del admin", asignado=admin)
    crear_problema(autor, titulo="Una", asignado=investigador)
    crear_problema(autor, titulo="Dos", asignado=investigador)
    en_estado(autor, "disponible", asignado=investigador)
    assert tareas_de(admin) == [(BANDEJA_SIN_ASIGNAR, 1), (BANDEJA_INICIAL, 1)]
    assert tareas_de(investigador) == [(BANDEJA_INICIAL, 2)]
    assert tareas_de(autor) == []


def test_candidatas_de_un_investigador_no_revelan_pendientes_ajenas() -> None:
    autor = crear_autor()
    investigador = crear_investigador()
    problema = crear_problema(autor, titulo="La propia", asignado=investigador)
    publica = en_estado(autor, "disponible", titulo="Publicada")
    mia = crear_problema(autor, titulo="Otra mía", asignado=investigador)
    crear_problema(autor, titulo="Pendiente ajena")
    assert set(candidatas_a_principal(problema, investigador)) == {publica, mia}


def test_candidatas_para_quien_no_revisa_ahi_no_hay() -> None:
    autor = crear_autor()
    problema = crear_problema(autor, titulo="La propia")
    en_estado(autor, "disponible", titulo="Publicada")
    ajeno = crear_investigador(crear_institucion("Otra universidad"))
    assert list(candidatas_a_principal(problema, ajeno)) == []
    assert list(candidatas_a_principal(problema, autor)) == []


def test_admin_ve_la_cola_de_todas_las_instituciones() -> None:
    autor = crear_autor()
    una = crear_problema(autor, institucion=crear_institucion())
    otra = crear_problema(autor, institucion=crear_institucion("Otra universidad"))
    admin = crear_autor("admin@ejemplo.cu", rol=Rol.ADMIN)
    assert set(cola_de(admin, BANDEJA_INICIAL)) == {una, otra}


def test_un_miembro_no_tiene_cola_ni_en_su_institucion() -> None:
    institucion = crear_institucion()
    miembro = crear_autor(institucion=institucion)
    crear_problema(miembro, institucion=institucion)
    assert list(cola_de(miembro, BANDEJA_INICIAL)) == []


def test_las_pendientes_mas_antiguas_van_primero() -> None:
    autor = crear_autor()
    primera = crear_problema(autor, titulo="Primera")
    segunda = crear_problema(autor, titulo="Segunda")
    admin = crear_autor("admin@ejemplo.cu", rol=Rol.ADMIN)
    assert list(cola_de(admin, "pendientes")) == [primera, segunda]


def test_en_publicadas_lo_tocado_hace_menos_va_primero() -> None:
    autor = crear_autor()
    primera = en_estado(autor, "disponible", titulo="Primera")
    segunda = en_estado(autor, "disponible", titulo="Segunda")
    primera.save()
    admin = crear_autor("admin@ejemplo.cu", rol=Rol.ADMIN)
    assert list(cola_de(admin, "publicadas")) == [primera, segunda]


def test_recorrer_la_cola_no_consulta_por_cada_fila() -> None:
    autor = crear_autor()
    for numero in range(4):
        crear_problema(autor, titulo=f"Problema {numero}")
    admin = crear_autor("admin@ejemplo.cu", rol=Rol.ADMIN)
    with CaptureQueriesContext(connection) as consultas:
        filas = [p.institucion.nombre for p in cola_de(admin, BANDEJA_INICIAL)]
    assert len(filas) == 4
    assert len(consultas) == 1


def test_la_ficha_trae_sus_relaciones_sin_consultas_de_mas() -> None:
    autor = crear_autor()
    problema = en_estado(autor, "disponible")
    for numero in range(3):
        crear_problema(
            crear_autor(f"unida{numero}@ejemplo.cu"),
            estado=Estado.FUSIONADA,
            fusionado_en=problema,
        )
    with CaptureQueriesContext(connection) as consultas:
        ficha = ficha_de_revision().get(pk=problema.pk)
        datos = (
            ficha.institucion.nombre,
            str(ficha.autor),
            list(ficha.adjuntos.all()),
            list(ficha.tematicas.all()),
            [str(unida.autor) for unida in ficha.fusionados.all()],
            ficha.niveles,
        )
    assert len(datos[4]) == 3
    assert datos[3] == [crear_tematica()]
    assert datos[5] == ["Maestría"]
    assert len(consultas) == 5


def test_candidatas_son_las_abiertas_de_su_institucion_sin_ella_misma() -> None:
    autor = crear_autor()
    problema = crear_problema(autor, titulo="La propia")
    abiertas = [
        en_estado(autor, estado, titulo=f"B {estado}")
        for estado in ("disponible", "en_desarrollo", "resuelto")
    ]
    abiertas.append(crear_problema(autor, titulo="A pendiente"))
    for estado in ("devuelta", "rechazada"):
        en_estado(autor, estado, titulo=f"Cerrada {estado}")
    crear_problema(autor, titulo="Ajena", institucion=crear_institucion("Otra universidad"))
    assert set(candidatas_a_principal(problema, crear_admin())) == set(abiertas)


def test_candidatas_van_por_titulo() -> None:
    autor = crear_autor()
    problema = crear_problema(autor, titulo="La propia")
    segunda = crear_problema(autor, titulo="Zeta")
    primera = crear_problema(autor, titulo="Alfa")
    candidatas: list[Problema] = list(candidatas_a_principal(problema, crear_admin()))
    assert candidatas == [primera, segunda]


# --- Catálogo público ---

PUBLICOS = ("disponible", "en_desarrollo", "resuelto")
PRIVADOS = ("pendiente", "devuelta", "rechazada", "fusionada")


def titulos(resultado: Iterable[Problema]) -> list[str]:
    return [problema.titulo for problema in resultado]


def test_el_catalogo_solo_trae_estados_publicos() -> None:
    autor = crear_autor()
    for estado in (*PUBLICOS, *PRIVADOS):
        en_estado(autor, estado, titulo=f"Estado {estado}")
    publicos = {f"Estado {estado}" for estado in PUBLICOS}
    # La fusionada crea además su principal pendiente; ninguna de las dos es pública.
    assert set(titulos(catalogo())) == publicos


@pytest.mark.parametrize("estado", [*PRIVADOS, "inventado", "", "DISPONIBLE"])
def test_pedir_un_estado_privado_o_falso_no_filtra_nada_privado(estado: str) -> None:
    autor = crear_autor()
    en_estado(autor, "disponible", titulo="Publicado")
    en_estado(autor, "pendiente", titulo="Secreto")
    assert titulos(catalogo(estado=estado)) == ["Publicado"]


def test_filtra_por_estado_publico() -> None:
    autor = crear_autor()
    for estado in PUBLICOS:
        en_estado(autor, estado, titulo=estado)
    assert titulos(catalogo(estado="en_desarrollo")) == ["en_desarrollo"]


def test_filtra_por_nivel() -> None:
    autor = crear_autor()
    en_estado(autor, "disponible", titulo="De maestría", nivel="maestria")
    en_estado(autor, "disponible", titulo="De doctorado", nivel="doctorado")
    assert titulos(catalogo(nivel="doctorado")) == ["De doctorado"]


def test_filtra_por_institucion() -> None:
    autor = crear_autor()
    otra = crear_institucion("Otra universidad")
    en_estado(autor, "disponible", titulo="Propio")
    en_estado(autor, "disponible", titulo="Ajeno", institucion=otra)
    assert titulos(catalogo(institucion=otra)) == ["Ajeno"]


def test_filtra_por_tematica_sin_repetir_problemas_con_varias() -> None:
    autor = crear_autor()
    redes = crear_tematica("Redes", "redes")
    con_ambas = en_estado(autor, "disponible", titulo="Con ambas")
    con_ambas.tematicas.add(redes)
    en_estado(autor, "disponible", titulo="Solo señales")
    assert titulos(catalogo(tematica=redes)) == ["Con ambas"]
    assert sorted(titulos(catalogo(tematica=crear_tematica()))) == ["Con ambas", "Solo señales"]


def test_filtra_por_proyecto() -> None:
    autor = crear_autor()
    proyecto = crear_proyecto(crear_institucion())
    en_estado(autor, "disponible", titulo="Del proyecto", proyecto=proyecto)
    en_estado(autor, "disponible", titulo="Suelto")
    assert titulos(catalogo(proyecto=proyecto)) == ["Del proyecto"]


def test_los_filtros_se_combinan() -> None:
    autor = crear_autor()
    en_estado(autor, "disponible", titulo="Encaja", nivel="maestria")
    en_estado(autor, "resuelto", titulo="Otro estado", nivel="maestria")
    en_estado(autor, "disponible", titulo="Otro nivel", nivel="pregrado")
    assert titulos(catalogo(nivel="maestria", estado="disponible")) == ["Encaja"]


def test_sin_texto_los_mas_recientes_van_primero() -> None:
    autor = crear_autor()
    vieja = en_estado(autor, "disponible", titulo="Vieja")
    nueva = en_estado(autor, "disponible", titulo="Nueva")
    Problema.objects.filter(pk=vieja.pk).update(actualizado=nueva.actualizado - timedelta(days=1))
    assert titulos(catalogo()) == ["Nueva", "Vieja"]


@pytest.mark.parametrize("buscado", ["deteccion", "DETECCIÓN", "detección", "  deteccion  "])
def test_la_busqueda_no_distingue_tildes_ni_mayusculas_ni_espacios(buscado: str) -> None:
    en_estado(crear_autor(), "disponible", titulo="Detección de fallos")
    assert titulos(catalogo(texto=buscado)) == ["Detección de fallos"]


def test_la_busqueda_encuentra_la_tilde_aunque_se_escriba_sin_ella_en_el_dato() -> None:
    en_estado(crear_autor(), "disponible", titulo="Informatica educativa")
    assert titulos(catalogo(texto="informática")) == ["Informatica educativa"]


def test_la_busqueda_entiende_plurales_y_formas_del_español() -> None:
    en_estado(crear_autor(), "disponible", titulo="Fallos en redes universitarias")
    assert titulos(catalogo(texto="fallo")) == ["Fallos en redes universitarias"]
    assert titulos(catalogo(texto="red universitaria")) == ["Fallos en redes universitarias"]


def test_la_busqueda_encuentra_la_ñ() -> None:
    en_estado(crear_autor(), "disponible", titulo="Enseñanza de la programación")
    assert titulos(catalogo(texto="ensenanza")) == ["Enseñanza de la programación"]
    assert titulos(catalogo(texto="enseñanza")) == ["Enseñanza de la programación"]


@pytest.mark.parametrize(
    "campo", ["descripcion", "justificacion", "palabras_clave", "entidad_beneficiaria"]
)
def test_la_busqueda_mira_todos_los_campos_de_texto(campo: str) -> None:
    en_estado(crear_autor(), "disponible", titulo="Sin pistas", **{campo: "criptografía"})
    assert titulos(catalogo(texto="criptografia")) == ["Sin pistas"]


def test_la_busqueda_no_devuelve_lo_que_no_coincide() -> None:
    en_estado(crear_autor(), "disponible", titulo="Redes de datos")
    assert titulos(catalogo(texto="astronomía")) == []


def test_la_busqueda_pone_primero_lo_que_coincide_en_el_titulo() -> None:
    autor = crear_autor()
    en_estado(autor, "disponible", titulo="Otro asunto", justificacion="trata de seguridad")
    en_estado(autor, "disponible", titulo="Seguridad en redes")
    assert titulos(catalogo(texto="seguridad")) == ["Seguridad en redes", "Otro asunto"]


def test_la_busqueda_nunca_trae_lo_privado_aunque_coincida() -> None:
    autor = crear_autor()
    en_estado(autor, "disponible", titulo="Seguridad pública")
    en_estado(autor, "pendiente", titulo="Seguridad secreta")
    en_estado(autor, "rechazada", titulo="Seguridad rechazada")
    assert titulos(catalogo(texto="seguridad")) == ["Seguridad pública"]


def test_la_busqueda_respeta_los_demas_filtros() -> None:
    autor = crear_autor()
    en_estado(autor, "disponible", titulo="Seguridad de datos", nivel="pregrado")
    en_estado(autor, "disponible", titulo="Seguridad de redes", nivel="doctorado")
    assert titulos(catalogo(texto="seguridad", nivel="doctorado")) == ["Seguridad de redes"]


@pytest.mark.parametrize(
    "texto", ['"', "-", "or", '"a" or -', "a & b | !c", "(", "'; drop table--", "%", "\\"]
)
def test_un_texto_con_simbolos_no_rompe_la_busqueda(texto: str) -> None:
    en_estado(crear_autor(), "disponible", titulo="Algo normal")
    assert isinstance(titulos(catalogo(texto=texto)), list)


def test_un_texto_en_blanco_equivale_a_no_buscar() -> None:
    en_estado(crear_autor(), "disponible", titulo="Uno")
    assert titulos(catalogo(texto="   ")) == ["Uno"]


def test_la_lista_del_catalogo_no_consulta_por_cada_fila() -> None:
    autor = crear_autor()
    for numero in range(5):
        en_estado(autor, "disponible", titulo=f"Problema {numero}")
    with CaptureQueriesContext(connection) as consultas:
        filas = [(p.institucion.nombre, list(p.tematicas.all()), p.niveles) for p in catalogo()]
    assert len(filas) == 5
    assert len(consultas) == 3


def test_sin_acentos_quita_tildes_dieresis_y_virgulilla() -> None:
    assert sin_acentos("Ñandú árbol güero Éxito") == "Nandu arbol guero Exito"


def test_sin_acentos_deja_igual_lo_que_no_tiene() -> None:
    assert sin_acentos("redes 2026") == "redes 2026"
    assert sin_acentos("") == ""


def test_los_filtros_solo_ofrecen_lo_que_tiene_problemas_publicos() -> None:
    autor = crear_autor()
    publica = crear_institucion("Con publicados")
    vacia = crear_institucion("Sin publicados")
    en_estado(autor, "disponible", institucion=publica)
    en_estado(autor, "disponible", institucion=publica, titulo="Segundo")
    crear_problema(autor, institucion=vacia)
    en_estado(autor, "rechazada", institucion=vacia)
    assert list(instituciones_del_catalogo()) == [publica]


def test_las_tematicas_y_proyectos_sin_publicados_no_se_ofrecen() -> None:
    autor = crear_autor()
    usada = crear_tematica()
    sin_uso = crear_tematica("Sin uso", "sin-uso")
    crear_problema(autor).tematicas.add(sin_uso)
    en_estado(autor, "disponible", proyecto=crear_proyecto(crear_institucion()))
    assert list(tematicas_del_catalogo()) == [usada]
    assert [proyecto.nombre for proyecto in proyectos_del_catalogo()] == ["Proyecto"]


def test_ficha_publica_no_trae_lo_privado() -> None:
    autor = crear_autor()
    publico = en_estado(autor, "disponible")
    privados = [en_estado(autor, estado) for estado in PRIVADOS]
    encontrados = set(ficha_publica().values_list("pk", flat=True))
    assert encontrados == {publico.pk}
    assert not encontrados & {p.pk for p in privados}


def test_ficha_publica_carga_todo_lo_que_muestra_en_pocas_consultas() -> None:
    autor = crear_autor()
    principal = en_estado(autor, "disponible")
    for numero in range(3):
        crear_problema(
            crear_autor(f"otro{numero}@ejemplo.cu"), estado="fusionada", fusionado_en=principal
        )
    with CaptureQueriesContext(connection) as consultas:
        ficha = ficha_publica().get(pk=principal.pk)
        autores_publicos(ficha)
        datos = (
            ficha.institucion.nombre,
            list(ficha.adjuntos.all()),
            list(ficha.tematicas.all()),
            ficha.niveles,
            [getattr(parte, ATRIBUTO_TESIS) for parte in ficha.partes.all()],
        )
    assert len(datos[2]) == 1
    assert datos[3] == ["Maestría"]
    assert datos[4] == [[]]
    # Principal, adjuntos, temáticas, partes, tesis aceptadas y fusionados: no crece con las partes.
    assert len(consultas) == 6


def test_autores_publicos_acredita_al_autor_y_a_los_de_las_fusionadas() -> None:
    ana = crear_autor("ana@ejemplo.cu", first_name="Ana")
    luis = crear_autor("luis@ejemplo.cu", first_name="Luis")
    principal = en_estado(ana, "disponible")
    crear_problema(luis, estado="fusionada", fusionado_en=principal)
    ficha = ficha_publica().get(pk=principal.pk)
    assert autores_publicos(ficha) == ["Ana", "Luis"]


def test_autores_publicos_omite_a_quien_pidio_anonimato() -> None:
    ana = crear_autor("ana@ejemplo.cu", first_name="Ana")
    luis = crear_autor("luis@ejemplo.cu", first_name="Luis")
    principal = en_estado(ana, "disponible", anonimo=True)
    crear_problema(luis, estado="fusionada", fusionado_en=principal)
    crear_problema(luis, estado="fusionada", fusionado_en=principal, anonimo=True)
    ficha = ficha_publica().get(pk=principal.pk)
    assert autores_publicos(ficha) == ["Luis"]


def test_autores_publicos_no_repite_a_quien_fusiono_varias_veces() -> None:
    ana = crear_autor("ana@ejemplo.cu", first_name="Ana")
    luis = crear_autor("luis@ejemplo.cu", first_name="Luis")
    principal = en_estado(ana, "disponible")
    for _ in range(2):
        crear_problema(luis, estado="fusionada", fusionado_en=principal)
    crear_problema(ana, estado="fusionada", fusionado_en=principal)
    ficha = ficha_publica().get(pk=principal.pk)
    assert autores_publicos(ficha) == ["Ana", "Luis"]


def test_autores_publicos_todos_anonimos_devuelve_vacio() -> None:
    principal = en_estado(crear_autor(), "disponible", anonimo=True)
    assert autores_publicos(ficha_publica().get(pk=principal.pk)) == []


def test_autores_publicos_nunca_usa_el_correo() -> None:
    principal = en_estado(crear_autor("secreto@ejemplo.cu"), "disponible")
    nombres = autores_publicos(ficha_publica().get(pk=principal.pk))
    assert nombres
    assert all("secreto" not in nombre and "@" not in nombre for nombre in nombres)


def test_el_filtro_de_nivel_encuentra_un_problema_si_alguna_parte_lo_tiene() -> None:
    problema = en_estado(crear_autor(), "disponible", titulo="Con dos niveles", nivel="pregrado")
    crear_parte(problema, titulo="Otra", nivel="doctorado")
    assert titulos(catalogo(nivel="doctorado")) == ["Con dos niveles"]
    assert titulos(catalogo(nivel="pregrado")) == ["Con dos niveles"]
    assert titulos(catalogo(nivel="maestria")) == []


def test_el_filtro_de_nivel_no_repite_el_problema_con_dos_partes_del_mismo_nivel() -> None:
    problema = en_estado(crear_autor(), "disponible", titulo="Repetido", nivel="maestria")
    crear_parte(problema, titulo="Otra", nivel="maestria")
    assert titulos(catalogo(nivel="maestria")) == ["Repetido"]


def test_el_filtro_de_nivel_se_combina_con_la_busqueda_sin_repetir() -> None:
    problema = en_estado(crear_autor(), "disponible", titulo="Seguridad de redes", nivel="maestria")
    crear_parte(problema, titulo="Otra", nivel="maestria")
    assert titulos(catalogo(texto="seguridad", nivel="maestria")) == ["Seguridad de redes"]
