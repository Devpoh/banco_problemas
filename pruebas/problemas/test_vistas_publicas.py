"""Descarga de adjuntos: la misma regla `puede_ver` que el problema, y siempre como descarga."""

from pathlib import Path
from typing import Any

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from banco.cuentas.models import Institucion, Usuario
from banco.cuentas.roles import Rol
from banco.problemas.consultas import CATALOGO_POR_PAGINA
from banco.problemas.models import Adjunto, Problema
from pruebas.problemas.ayudas import (
    PDF,
    crear_autor,
    crear_institucion,
    crear_parte,
    crear_problema,
    en_estado,
    pdf,
)

pytestmark = pytest.mark.django_db


def adjunto_de(problema: Problema, nombre: str = "informe.pdf") -> Adjunto:
    return Adjunto.objects.create(problema=problema, archivo=pdf(nombre), nombre_original=nombre)


def descargar(cliente: Client, adjunto: Adjunto) -> Any:
    return cliente.get(reverse("descargar_adjunto", args=[adjunto.pk]))


def cliente_de(correo: str, **campos: Any) -> Client:
    cliente = Client()
    cliente.force_login(
        crear_autor(correo, **campos), backend="django.contrib.auth.backends.ModelBackend"
    )
    return cliente


def test_el_autor_descarga_su_adjunto_como_archivo() -> None:
    autor = crear_autor()
    adjunto = adjunto_de(crear_problema(autor), "Informe técnico.pdf")
    cliente = Client()
    cliente.force_login(autor, backend="django.contrib.auth.backends.ModelBackend")
    respuesta = descargar(cliente, adjunto)
    assert respuesta.status_code == 200
    assert b"".join(respuesta.streaming_content) == PDF
    assert respuesta["Content-Disposition"].startswith("attachment;")
    assert "Informe" in respuesta["Content-Disposition"]
    assert respuesta["Cache-Control"] == "private"
    assert respuesta["X-Content-Type-Options"] == "nosniff"


def test_anonimo_no_descarga_adjuntos_de_una_propuesta_pendiente() -> None:
    adjunto = adjunto_de(crear_problema(crear_autor()))
    assert descargar(Client(), adjunto).status_code == 404


def test_otro_miembro_no_descarga_adjuntos_ajenos() -> None:
    adjunto = adjunto_de(crear_problema(crear_autor()))
    assert descargar(cliente_de("intruso@ejemplo.cu"), adjunto).status_code == 404


def test_investigador_de_la_institucion_descarga_el_adjunto_pendiente() -> None:
    problema = crear_problema(crear_autor())
    adjunto = adjunto_de(problema)
    revisor = cliente_de("rev@ejemplo.cu", rol=Rol.INVESTIGADOR, institucion=problema.institucion)
    assert descargar(revisor, adjunto).status_code == 404
    problema.asignado = Usuario.objects.get(email="rev@ejemplo.cu")
    problema.save()
    assert descargar(revisor, adjunto).status_code == 200


def test_investigador_de_otra_institucion_no_descarga_el_adjunto() -> None:
    adjunto = adjunto_de(crear_problema(crear_autor()))
    revisor = cliente_de(
        "rev@ejemplo.cu", rol=Rol.INVESTIGADOR, institucion=crear_institucion("Otra universidad")
    )
    assert descargar(revisor, adjunto).status_code == 404


def test_admin_descarga_cualquier_adjunto() -> None:
    adjunto = adjunto_de(crear_problema(crear_autor()))
    assert descargar(cliente_de("admin@ejemplo.cu", rol=Rol.ADMIN), adjunto).status_code == 200


@pytest.mark.parametrize("estado", ["disponible", "en_desarrollo", "resuelto"])
def test_los_adjuntos_de_un_problema_publico_los_descarga_cualquiera(estado: str) -> None:
    problema = crear_problema(crear_autor(), estado=estado, nivel="pregrado")
    assert descargar(Client(), adjunto_de(problema)).status_code == 200


@pytest.mark.parametrize("estado", ["devuelta", "rechazada"])
def test_los_adjuntos_de_devueltas_y_rechazadas_no_son_publicos(estado: str) -> None:
    problema = crear_problema(crear_autor(), estado=estado, motivo="Motivo")
    assert descargar(Client(), adjunto_de(problema)).status_code == 404


def test_si_el_archivo_ya_no_esta_en_disco_responde_404(media_temporal: Path) -> None:
    adjunto = adjunto_de(crear_problema(crear_autor(), estado="disponible", nivel="pregrado"))
    (media_temporal / adjunto.archivo.name).unlink()
    assert descargar(Client(), adjunto).status_code == 404


def test_un_adjunto_inexistente_responde_404() -> None:
    assert Client().get(reverse("descargar_adjunto", args=[999_999])).status_code == 404


# --- Catálogo y detalle públicos ---

PRIVADOS = ("pendiente", "devuelta", "rechazada", "fusionada")
PUBLICOS = ("disponible", "en_desarrollo", "resuelto")
CORREO_AUTOR = "secreto.autor@ejemplo.cu"


def pagina(cliente: Client, nombre: str, *argumentos: int, **parametros: Any) -> Any:
    return cliente.get(reverse(nombre, args=argumentos), parametros)


def clientes_por_rol(institucion: Institucion) -> dict[str, Client]:
    """Anónimo, un miembro, un investigador de la institución, otro de fuera y un admin."""
    return {
        "anonimo": Client(),
        "miembro": cliente_de("miembro@ejemplo.cu"),
        "investigador": cliente_de("inv@ejemplo.cu", rol=Rol.INVESTIGADOR, institucion=institucion),
        "investigador_ajeno": cliente_de(
            "ajeno@ejemplo.cu", rol=Rol.INVESTIGADOR, institucion=crear_institucion("Otra")
        ),
        "admin": cliente_de("admin@ejemplo.cu", rol=Rol.ADMIN),
    }


def test_el_catalogo_lo_ve_cualquiera_y_lista_los_publicos() -> None:
    en_estado(crear_autor(), "disponible", titulo="Visible para todos")
    respuesta = pagina(Client(), "catalogo")
    assert respuesta.status_code == 200
    assert "Visible para todos" in respuesta.content.decode()


@pytest.mark.parametrize(
    "rol", ["anonimo", "miembro", "investigador", "investigador_ajeno", "admin"]
)
def test_el_catalogo_nunca_muestra_lo_privado_a_ningun_rol(rol: str) -> None:
    institucion = crear_institucion()
    autor = crear_autor()
    for estado in PUBLICOS:
        en_estado(autor, estado, titulo=f"Publico {estado}")
    for estado in PRIVADOS:
        en_estado(autor, estado, titulo=f"Privado {estado}")
    contenido = pagina(clientes_por_rol(institucion)[rol], "catalogo").content.decode()
    assert all(f"Publico {estado}" in contenido for estado in PUBLICOS)
    assert "Privado" not in contenido


def test_el_autor_tampoco_ve_su_propuesta_pendiente_en_el_catalogo() -> None:
    autor = crear_autor()
    crear_problema(autor, titulo="Mi propuesta pendiente")
    cliente = Client()
    cliente.force_login(autor, backend="django.contrib.auth.backends.ModelBackend")
    assert "Mi propuesta pendiente" not in pagina(cliente, "catalogo").content.decode()


def test_el_catalogo_y_el_detalle_nunca_muestran_el_correo_del_autor() -> None:
    publico = en_estado(crear_autor(CORREO_AUTOR, first_name="Rosa"), "disponible")
    for respuesta in (pagina(Client(), "catalogo"), pagina(Client(), "detalle", publico.pk)):
        contenido = respuesta.content.decode()
        assert "secreto.autor" not in contenido
        assert "@ejemplo.cu" not in contenido


def test_el_catalogo_filtra_por_la_url() -> None:
    autor = crear_autor()
    en_estado(autor, "disponible", titulo="De pregrado", nivel="pregrado")
    en_estado(autor, "disponible", titulo="De doctorado", nivel="doctorado")
    contenido = pagina(Client(), "catalogo", nivel="doctorado").content.decode()
    assert "De doctorado" in contenido
    assert "De pregrado" not in contenido


def test_el_catalogo_busca_por_la_url_sin_tildes() -> None:
    en_estado(crear_autor(), "disponible", titulo="Detección de fallos")
    en_estado(crear_autor("otro@ejemplo.cu"), "disponible", titulo="Otro asunto")
    contenido = pagina(Client(), "catalogo", texto="deteccion").content.decode()
    assert "Detección de fallos" in contenido
    assert "Otro asunto" not in contenido


@pytest.mark.parametrize(
    "parametros",
    [
        {"nivel": "inventado"},
        {"institucion": "abc"},
        {"institucion": "999999"},
        {"tematica": "\x00"},
        {"proyecto": "-5"},
        {"estado": "pendiente"},
        {"texto": "\x00"},
        {"texto": "x" * 5000},
        {"texto": '"" or -- ( &'},
        {"pagina": "abc"},
        {"pagina": "999999"},
        {"pagina": "-1"},
        {"pagina": "\x00"},
    ],
)
def test_un_parametro_malo_no_tumba_el_catalogo(parametros: dict[str, str]) -> None:
    en_estado(crear_autor(), "disponible", titulo="Sigue ahí")
    en_estado(crear_autor("otra@ejemplo.cu"), "pendiente", titulo="Pendiente oculta")
    respuesta = pagina(Client(), "catalogo", **parametros)
    assert respuesta.status_code == 200
    assert "Pendiente oculta" not in respuesta.content.decode()


def test_un_estado_privado_en_la_url_no_revela_nada() -> None:
    en_estado(crear_autor(), "pendiente", titulo="Pendiente oculta")
    contenido = pagina(Client(), "catalogo", estado="pendiente").content.decode()
    assert "Pendiente oculta" not in contenido


def test_el_catalogo_escapa_el_texto_de_los_usuarios() -> None:
    en_estado(crear_autor(), "disponible", titulo="<script>alert(1)</script>")
    contenido = pagina(Client(), "catalogo", texto='"><img src=x>').content.decode()
    assert "<img src=x>" not in contenido
    contenido = pagina(Client(), "catalogo").content.decode()
    assert "<script>alert(1)</script>" not in contenido
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in contenido


def test_el_catalogo_pagina_y_conserva_los_filtros_en_los_enlaces() -> None:
    autor = crear_autor()
    for numero in range(CATALOGO_POR_PAGINA + 1):
        en_estado(autor, "disponible", titulo=f"Problema {numero:02d}", nivel="maestria")
    primera = pagina(Client(), "catalogo", nivel="maestria").content.decode()
    assert primera.count('class="tarjeta ') == CATALOGO_POR_PAGINA
    assert "nivel=maestria&amp;pagina=2" in primera
    assert "Página 1 de 2" in primera
    segunda = pagina(Client(), "catalogo", nivel="maestria", pagina=2).content.decode()
    assert segunda.count('class="tarjeta ') == 1
    assert "nivel=maestria&amp;pagina=1" in segunda


def test_el_catalogo_sin_filtros_ni_segunda_pagina_no_ofrece_paginacion() -> None:
    en_estado(crear_autor(), "disponible")
    contenido = pagina(Client(), "catalogo").content.decode()
    assert "Páginas del catálogo" not in contenido
    assert "Quitar los filtros" not in contenido


def test_el_catalogo_vacio_invita_a_proponer() -> None:
    contenido = pagina(Client(), "catalogo").content.decode()
    assert "Todavía no hay problemas publicados" in contenido
    assert reverse("proponer") in contenido


def test_una_busqueda_sin_resultados_ofrece_quitar_los_filtros() -> None:
    en_estado(crear_autor(), "disponible")
    contenido = pagina(Client(), "catalogo", texto="astronomía").content.decode()
    assert "Ningún problema coincide" in contenido
    assert "Quitar los filtros" in contenido
    assert 'value="astronomía"' in contenido


def test_el_resumen_cuenta_los_resultados_en_singular_y_plural() -> None:
    autor = crear_autor()
    en_estado(autor, "disponible", titulo="Uno")
    assert "1 problema." in pagina(Client(), "catalogo").content.decode()
    en_estado(autor, "disponible", titulo="Dos")
    assert "2 problemas." in pagina(Client(), "catalogo").content.decode()


def test_el_catalogo_funciona_sin_javascript_y_carga_htmx_desde_static() -> None:
    contenido = pagina(Client(), "catalogo").content.decode()
    assert 'method="get"' in contenido
    assert 'type="submit"' in contenido
    assert 'src="/static/vendor/htmx.min.js"' in contenido
    assert "https://" not in contenido.split("<footer")[0]
    assert "includeIndicatorStyles" in contenido


def test_las_listas_de_filtros_ofrecen_solo_lo_publico() -> None:
    publica = crear_institucion("Con publicados")
    en_estado(crear_autor(), "disponible", institucion=publica)
    crear_problema(crear_autor("otro@ejemplo.cu"), institucion=crear_institucion("Solo pendientes"))
    contenido = pagina(Client(), "catalogo").content.decode()
    assert "Con publicados" in contenido
    assert "Solo pendientes" not in contenido


def test_el_catalogo_hace_las_mismas_consultas_con_mas_problemas() -> None:
    autor = crear_autor()
    en_estado(autor, "disponible", titulo="Primero")
    with CaptureQueriesContext(connection) as pocas:
        pagina(Client(), "catalogo")
    for numero in range(8):
        en_estado(autor, "disponible", titulo=f"Otro {numero}")
    with CaptureQueriesContext(connection) as muchas:
        pagina(Client(), "catalogo")
    assert len(muchas) == len(pocas)


@pytest.mark.parametrize("estado", PUBLICOS)
def test_el_detalle_publico_muestra_el_problema_completo(estado: str) -> None:
    autor = crear_autor(CORREO_AUTOR, first_name="Rosa")
    problema = en_estado(
        autor,
        estado,
        titulo="Detección temprana",
        descripcion="Texto de la descripción",
        justificacion="Texto del impacto",
        entidad_beneficiaria="Dirección de redes",
        palabras_clave="redes, fallos",
    )
    adjunto = adjunto_de(problema, "Informe técnico.pdf")
    contenido = pagina(Client(), "detalle", problema.pk).content.decode()
    for esperado in (
        "Detección temprana",
        "Texto de la descripción",
        "Texto del impacto",
        "Dirección de redes",
        "redes, fallos",
        "Maestría",
        "Universidad de Ñames",
        "Señales",
        "Rosa",
        "Informe técnico.pdf",
        reverse("descargar_adjunto", args=[adjunto.pk]),
    ):
        assert esperado in contenido
    assert "Autoría reservada" not in contenido


@pytest.mark.parametrize(
    "rol", ["anonimo", "miembro", "investigador", "investigador_ajeno", "admin"]
)
@pytest.mark.parametrize("estado", PRIVADOS)
def test_el_detalle_de_lo_no_publico_no_existe_para_nadie(estado: str, rol: str) -> None:
    problema = en_estado(crear_autor(), estado, titulo="Secreto de la cola")
    institucion = problema.institucion
    respuesta = pagina(clientes_por_rol(institucion)[rol], "detalle", problema.pk)
    assert respuesta.status_code == 404
    assert "Secreto de la cola" not in respuesta.content.decode()


def test_el_detalle_de_lo_no_publico_no_existe_ni_para_su_autor() -> None:
    autor = crear_autor()
    problema = crear_problema(autor, titulo="Mi propuesta")
    cliente = Client()
    cliente.force_login(autor, backend="django.contrib.auth.backends.ModelBackend")
    assert pagina(cliente, "detalle", problema.pk).status_code == 404


def test_un_problema_inexistente_responde_404() -> None:
    assert pagina(Client(), "detalle", 999_999).status_code == 404


def test_el_detalle_oculta_el_nombre_de_quien_pidio_anonimato() -> None:
    problema = en_estado(
        crear_autor(first_name="Rosa", last_name="Pérez"), "disponible", anonimo=True
    )
    contenido = pagina(Client(), "detalle", problema.pk).content.decode()
    assert "Rosa" not in contenido
    assert "Pérez" not in contenido
    assert "Autoría reservada" in contenido


def test_el_detalle_acredita_tambien_a_los_autores_de_lo_fusionado() -> None:
    principal = en_estado(crear_autor(first_name="Rosa"), "disponible")
    crear_problema(
        crear_autor("luis@ejemplo.cu", first_name="Luis"),
        estado="fusionada",
        fusionado_en=principal,
    )
    contenido = pagina(Client(), "detalle", principal.pk).content.decode()
    assert "Rosa, Luis" in contenido


def test_el_detalle_no_enlaza_a_propuestas_fusionadas_ni_a_las_que_se_unieron() -> None:
    principal = en_estado(crear_autor(), "disponible")
    unida = crear_problema(
        crear_autor("luis@ejemplo.cu"),
        titulo="Texto de la unida",
        estado="fusionada",
        fusionado_en=principal,
    )
    contenido = pagina(Client(), "detalle", principal.pk).content.decode()
    assert "Texto de la unida" not in contenido
    assert pagina(Client(), "detalle", unida.pk).status_code == 404


def test_el_detalle_escapa_el_texto_de_los_usuarios() -> None:
    problema = en_estado(
        crear_autor(),
        "disponible",
        titulo="<b>negrita</b>",
        descripcion="<script>alert(1)</script>\nsegunda línea",
        justificacion="<img src=x onerror=alert(1)>",
    )
    contenido = pagina(Client(), "detalle", problema.pk).content.decode()
    assert "<script>alert(1)</script>" not in contenido
    assert "<img src=x" not in contenido
    assert "<b>negrita</b>" not in contenido
    assert "&lt;script&gt;" in contenido
    assert "<br>" in contenido


def test_el_detalle_ofrece_la_revision_solo_a_quien_puede_revisar() -> None:
    problema = en_estado(crear_autor(), "disponible")
    clientes = clientes_por_rol(problema.institucion)
    enlace = reverse("revisar", args=[problema.pk])

    def con_enlace() -> set[str]:
        return {
            nombre
            for nombre, cliente in clientes.items()
            if enlace in pagina(cliente, "detalle", problema.pk).content.decode()
        }

    assert con_enlace() == {"admin"}
    problema.asignado = Usuario.objects.get(pk=clientes["investigador"].session["_auth_user_id"])
    problema.save()
    assert con_enlace() == {"investigador", "admin"}


def test_el_detalle_hace_las_mismas_consultas_con_mas_adjuntos_y_fusiones() -> None:
    principal = en_estado(crear_autor(), "disponible")
    adjunto_de(principal, "uno.pdf")
    with CaptureQueriesContext(connection) as pocas:
        pagina(Client(), "detalle", principal.pk)
    for numero in range(4):
        adjunto_de(principal, f"otro{numero}.pdf")
        crear_problema(
            crear_autor(f"f{numero}@ejemplo.cu"), estado="fusionada", fusionado_en=principal
        )
    with CaptureQueriesContext(connection) as muchas:
        pagina(Client(), "detalle", principal.pk)
    assert len(muchas) == len(pocas)


def test_la_portada_y_la_cabecera_llevan_al_catalogo() -> None:
    contenido = Client().get("/").content.decode()
    assert contenido.count(reverse("catalogo")) >= 4
    assert "?nivel=doctorado" in contenido


def test_el_catalogo_muestra_cada_nivel_de_las_partes_una_sola_vez() -> None:
    problema = en_estado(crear_autor(), "disponible", titulo="Con dos niveles", nivel="pregrado")
    crear_parte(problema, titulo="Otra", nivel="doctorado")
    crear_parte(problema, titulo="Y otra", nivel="doctorado")
    contenido = pagina(Client(), "catalogo").content.decode()
    cabeza = contenido.split('class="tarjeta__cabeza"')[1].split("tarjeta__titulo")[0]
    assert cabeza.count("Pregrado</span>") == 1
    assert cabeza.count("Doctorado</span>") == 1
    assert "Maestría" not in cabeza
