"""Proponer, Mis propuestas y corregir: matriz rol × URL y recorridos completos."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from allauth.account.models import EmailAddress
from django.core import mail
from django.test import Client
from django.urls import reverse

from banco.cuentas.models import Usuario
from banco.cuentas.roles import Rol
from banco.problemas.consultas import PROPUESTAS_POR_PAGINA
from banco.problemas.flujo import SITUACION_PARA_EL_AUTOR, Estado
from banco.problemas.models import Adjunto, Problema
from banco.problemas.validadores import (
    ERROR_CANTIDAD,
    ERROR_CONTENIDO,
    ERROR_INSTITUCION_CON_UNIDAS,
    ERROR_PROYECTO,
)
from banco.problemas.vistas_autor import (
    MENSAJE_CORRECCION_ENVIADA,
    MENSAJE_PROPUESTA_ENVIADA,
    MENSAJE_VERIFICAR,
)
from pruebas.problemas.ayudas import (
    crear_autor,
    crear_institucion,
    crear_problema,
    crear_proyecto,
    datos_partes,
    pdf,
)

pytestmark = pytest.mark.django_db
MOTIVO = "Falta precisar el contexto"
URL_PROPONER = "/problemas/proponer/"
URL_MIS_PROPUESTAS = "/problemas/mis-propuestas/"


def entrar(usuario: Usuario, *, verificado: bool = True) -> Client:
    EmailAddress.objects.update_or_create(
        user=usuario,
        email=usuario.email,
        defaults={"verified": verificado, "primary": True},
    )
    cliente = Client()
    cliente.force_login(usuario, backend="django.contrib.auth.backends.ModelBackend")
    return cliente


def datos_post(**cambios: Any) -> dict[str, Any]:
    datos = {
        "titulo": "Detección de años atípicos",
        "descripcion": "Descripción del problema",
        "justificacion": "Por qué importa",
        "palabras_clave": "datos, señales",
        "entidad_beneficiaria": "UCI",
        "institucion": crear_institucion().pk,
        "proyecto": "",
        **datos_partes(),
    }
    return {**datos, **cambios}


def url_corregir(problema: Problema) -> str:
    return reverse("corregir", args=[problema.pk])


def devuelta_de(autor: Usuario, **campos: Any) -> Problema:
    return crear_problema(autor, estado=Estado.DEVUELTA.value, motivo=MOTIVO, **campos)


# --- matriz rol × URL ---


@pytest.mark.parametrize("url", [URL_PROPONER, URL_MIS_PROPUESTAS])
def test_anonimo_va_a_entrar_antes_de_proponer_o_ver_sus_propuestas(url: str) -> None:
    respuesta = Client().get(url)
    assert respuesta.status_code == 302
    assert respuesta["Location"].startswith("/cuentas/login/")
    assert f"next={url}" in respuesta["Location"]


@pytest.mark.parametrize("rol", list(Rol))
@pytest.mark.parametrize("url", [URL_PROPONER, URL_MIS_PROPUESTAS])
def test_cada_rol_con_correo_verificado_ve_proponer_y_sus_propuestas(rol: Rol, url: str) -> None:
    respuesta = entrar(crear_autor(f"{rol.value}@ejemplo.cu", rol=rol)).get(url)
    assert respuesta.status_code == 200


def test_con_el_correo_sin_verificar_no_se_propone_y_se_manda_a_confirmarlo() -> None:
    cliente = entrar(crear_autor(), verificado=False)
    respuesta = cliente.get(URL_PROPONER, follow=True)
    assert respuesta.redirect_chain[0] == ("/cuentas/email/", 302)
    assert MENSAJE_VERIFICAR in respuesta.content.decode()
    respuesta = cliente.post(URL_PROPONER, datos_post())
    assert respuesta.status_code == 302
    assert Problema.objects.count() == 0


def test_correo_sin_verificar_si_ve_sus_propuestas() -> None:
    assert entrar(crear_autor(), verificado=False).get(URL_MIS_PROPUESTAS).status_code == 200


def test_anonimo_no_corrige_una_propuesta() -> None:
    problema = devuelta_de(crear_autor())
    respuesta = Client().get(url_corregir(problema))
    assert respuesta.status_code == 302
    assert respuesta["Location"].startswith("/cuentas/login/")


def test_el_autor_abre_el_formulario_de_su_propuesta_devuelta() -> None:
    autor = crear_autor()
    respuesta = entrar(autor).get(url_corregir(devuelta_de(autor)))
    contenido = respuesta.content.decode()
    assert respuesta.status_code == 200
    assert MOTIVO in contenido
    assert "Enviar corrección" in contenido


def test_otro_miembro_no_sabe_que_la_propuesta_existe() -> None:
    problema = devuelta_de(crear_autor())
    cliente = entrar(crear_autor("intruso@ejemplo.cu"))
    assert cliente.get(url_corregir(problema)).status_code == 404
    assert cliente.post(url_corregir(problema), datos_post(titulo="Robada")).status_code == 404
    problema.refresh_from_db()
    assert problema.titulo != "Robada"


def test_investigador_de_otra_institucion_no_ve_la_propuesta() -> None:
    problema = devuelta_de(crear_autor())
    otra = crear_institucion("Otra universidad")
    revisor = crear_autor("revisor@ejemplo.cu", rol=Rol.INVESTIGADOR, institucion=otra)
    assert entrar(revisor).get(url_corregir(problema)).status_code == 404


@pytest.mark.parametrize("rol", [Rol.INVESTIGADOR, Rol.ADMIN])
def test_quien_revisa_ve_la_propuesta_pero_no_la_corrige_por_el_autor(rol: Rol) -> None:
    problema = devuelta_de(crear_autor())
    revisor = crear_autor("revisor@ejemplo.cu", rol=rol, institucion=problema.institucion)
    problema.asignado = revisor
    problema.save()
    cliente = entrar(revisor)
    assert cliente.get(url_corregir(problema)).status_code == 403
    assert cliente.post(url_corregir(problema), datos_post(titulo="Cambiada")).status_code == 403
    problema.refresh_from_db()
    assert problema.estado == Estado.DEVUELTA
    assert problema.titulo != "Cambiada"


@pytest.mark.parametrize("estado", [Estado.PENDIENTE, Estado.RECHAZADA, Estado.FUSIONADA])
def test_el_autor_solo_corrige_si_fue_devuelta(estado: Estado) -> None:
    autor = crear_autor()
    campos: dict[str, Any] = {"estado": estado.value}
    if estado == Estado.RECHAZADA:
        campos["motivo"] = MOTIVO
    if estado == Estado.FUSIONADA:
        campos["fusionado_en"] = crear_problema(autor, titulo="Principal")
    problema = crear_problema(autor, **campos)
    assert entrar(autor).get(url_corregir(problema)).status_code == 403


def test_corregir_una_propuesta_inexistente_da_404() -> None:
    assert entrar(crear_autor()).get(reverse("corregir", args=[999_999])).status_code == 404


def test_un_post_sin_token_csrf_se_rechaza() -> None:
    autor = crear_autor()
    EmailAddress.objects.create(user=autor, email=autor.email, verified=True, primary=True)
    cliente = Client(enforce_csrf_checks=True)
    cliente.force_login(autor, backend="django.contrib.auth.backends.ModelBackend")
    assert cliente.post(URL_PROPONER, datos_post()).status_code == 403
    assert Problema.objects.count() == 0


# --- proponer ---


def test_el_formulario_ofrece_la_institucion_del_usuario_y_no_las_inactivas() -> None:
    institucion = crear_institucion("Mi universidad")
    crear_institucion("Cerrada", activa=False)
    contenido = entrar(crear_autor(institucion=institucion)).get(URL_PROPONER).content.decode()
    assert f'<option value="{institucion.pk}" selected>Mi universidad</option>' in contenido
    assert "Cerrada" not in contenido
    assert 'enctype="multipart/form-data"' in contenido
    assert "csrfmiddlewaretoken" in contenido


def test_proponer_guarda_la_propuesta_del_usuario_y_avisa(
    media_temporal: Path, django_capture_on_commit_callbacks: Callable[..., Any]
) -> None:
    autor = crear_autor(first_name="Ana", last_name="Pérez")
    cliente = entrar(autor)
    with django_capture_on_commit_callbacks(execute=True):
        respuesta = cliente.post(
            URL_PROPONER, {**datos_post(anonimo="on"), "adjuntos": [pdf(), pdf("otro.pdf")]}
        )
    assert respuesta.status_code == 302
    assert respuesta["Location"] == URL_MIS_PROPUESTAS
    problema = Problema.objects.get()
    assert problema.autor == autor
    assert problema.estado == Estado.PENDIENTE
    assert problema.anonimo is True
    assert problema.adjuntos.count() == 2
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [autor.email]
    assert f"http://testserver{URL_MIS_PROPUESTAS}" in mail.outbox[0].body
    asistido = cliente.get(URL_MIS_PROPUESTAS)
    assert MENSAJE_PROPUESTA_ENVIADA in asistido.content.decode()


def test_proponer_no_acepta_autor_estado_ni_clasificacion_del_cliente() -> None:
    autor = crear_autor()
    otro = crear_autor("otro@ejemplo.cu")
    cliente = entrar(autor)
    cliente.post(
        URL_PROPONER,
        datos_post(autor=otro.pk, estado="disponible", nivel="doctorado", motivo="x", rol="admin"),
    )
    problema = Problema.objects.get()
    assert problema.autor == autor
    assert problema.estado == Estado.PENDIENTE
    assert not problema.partes.exists()
    assert problema.motivo == ""
    autor.refresh_from_db()
    assert autor.rol == Rol.MIEMBRO


@pytest.mark.parametrize("campo", ["titulo", "descripcion", "justificacion", "palabras_clave"])
def test_proponer_sin_un_campo_obligatorio_muestra_el_error_y_no_guarda(campo: str) -> None:
    respuesta = entrar(crear_autor()).post(URL_PROPONER, datos_post(**{campo: ""}))
    assert respuesta.status_code == 200
    assert "Este campo es obligatorio." in respuesta.content.decode()
    assert Problema.objects.count() == 0


def test_un_adjunto_falso_se_rechaza_junto_al_campo_y_conserva_lo_escrito(
    media_temporal: Path,
) -> None:
    falso = pdf("falso.pdf", b"MZ no es un PDF")
    respuesta = entrar(crear_autor()).post(
        URL_PROPONER, {**datos_post(titulo="Mi título"), "adjuntos": [falso]}
    )
    contenido = respuesta.content.decode()
    assert respuesta.status_code == 200
    assert ERROR_CONTENIDO in contenido
    assert 'value="Mi título"' in contenido
    assert Problema.objects.count() == 0
    assert list(media_temporal.rglob("*.pdf")) == []


def test_cuatro_adjuntos_se_rechazan() -> None:
    respuesta = entrar(crear_autor()).post(
        URL_PROPONER, {**datos_post(), "adjuntos": [pdf() for _ in range(4)]}
    )
    assert ERROR_CANTIDAD in respuesta.content.decode()
    assert Problema.objects.count() == 0


def test_proyecto_de_otra_institucion_se_rechaza_junto_al_campo() -> None:
    proyecto = crear_proyecto(crear_institucion("Otra universidad"))
    respuesta = entrar(crear_autor()).post(URL_PROPONER, datos_post(proyecto=proyecto.pk))
    assert ERROR_PROYECTO in respuesta.content.decode()
    assert Problema.objects.count() == 0


def test_proponer_con_una_institucion_inactiva_se_rechaza() -> None:
    inactiva = crear_institucion("Cerrada", activa=False)
    respuesta = entrar(crear_autor()).post(URL_PROPONER, datos_post(institucion=inactiva.pk))
    assert respuesta.status_code == 200
    assert Problema.objects.count() == 0


# --- Mis propuestas ---


def test_mis_propuestas_sin_nada_invita_a_proponer() -> None:
    contenido = entrar(crear_autor()).get(URL_MIS_PROPUESTAS).content.decode()
    assert "Todavía no has propuesto ningún problema" in contenido
    assert URL_PROPONER in contenido


def test_mis_propuestas_muestra_solo_las_del_usuario() -> None:
    autor = crear_autor()
    crear_problema(autor, titulo="Mi propuesta")
    crear_problema(crear_autor("otro@ejemplo.cu"), titulo="Propuesta ajena")
    contenido = entrar(autor).get(URL_MIS_PROPUESTAS).content.decode()
    assert "Mi propuesta" in contenido
    assert "Propuesta ajena" not in contenido
    assert "otro@ejemplo.cu" not in contenido


def test_cada_estado_se_muestra_con_su_nombre_y_su_texto() -> None:
    autor = crear_autor()
    principal = crear_problema(autor, titulo="Principal", estado="disponible", nivel="pregrado")
    crear_problema(autor, titulo="P1")
    crear_problema(autor, titulo="P2", estado="devuelta", motivo=MOTIVO)
    crear_problema(autor, titulo="P3", estado="rechazada", motivo="Fuera de alcance")
    crear_problema(autor, titulo="P4", estado="fusionada", fusionado_en=principal)
    crear_problema(autor, titulo="P5", estado="en_desarrollo", nivel="pregrado")
    crear_problema(autor, titulo="P6", estado="resuelto", nivel="pregrado")
    contenido = entrar(autor).get(URL_MIS_PROPUESTAS).content.decode()
    for etiqueta in (
        "Pendiente",
        "Disponible",
        "Devuelta",
        "Rechazada",
        "Fusionada",
        "En desarrollo",
        "Resuelto",
    ):
        assert f">{etiqueta}</span>" in contenido
    for texto in SITUACION_PARA_EL_AUTOR.values():
        assert texto in contenido


def test_la_fusionada_sigue_a_una_principal_publica_y_la_nombra() -> None:
    autor = crear_autor()
    principal = crear_problema(
        crear_autor("otro@ejemplo.cu"),
        titulo="Principal publicada",
        estado="en_desarrollo",
        nivel="pregrado",
    )
    crear_problema(autor, titulo="Mi unida", estado="fusionada", fusionado_en=principal)
    contenido = entrar(autor).get(URL_MIS_PROPUESTAS).content.decode()
    assert "La propuesta principal, «Principal publicada», está ahora" in contenido
    assert "<strong>En desarrollo</strong>" in contenido


def test_la_fusionada_no_revela_el_titulo_de_una_principal_privada() -> None:
    autor = crear_autor()
    principal = crear_problema(crear_autor("otro@ejemplo.cu"), titulo="Título privado ajeno")
    crear_problema(autor, titulo="Mi unida", estado="fusionada", fusionado_en=principal)
    contenido = entrar(autor).get(URL_MIS_PROPUESTAS).content.decode()
    assert "Título privado ajeno" not in contenido
    assert "La propuesta principal está ahora" in contenido
    assert "<strong>Pendiente</strong>" in contenido


def test_una_propuesta_no_fusionada_no_habla_de_principal() -> None:
    autor = crear_autor()
    crear_problema(autor, titulo="Sola")
    assert "propuesta principal" not in entrar(autor).get(URL_MIS_PROPUESTAS).content.decode()


def test_el_motivo_aparece_solo_en_devueltas_y_rechazadas() -> None:
    autor = crear_autor()
    crear_problema(autor, titulo="Pendiente")
    contenido = entrar(autor).get(URL_MIS_PROPUESTAS).content.decode()
    assert "propuesta__motivo" not in contenido
    crear_problema(autor, titulo="Devuelta", estado="devuelta", motivo=MOTIVO)
    contenido = entrar(autor).get(URL_MIS_PROPUESTAS).content.decode()
    assert MOTIVO in contenido


def test_solo_la_devuelta_ofrece_corregir() -> None:
    autor = crear_autor()
    crear_problema(autor, titulo="Pendiente")
    cliente = entrar(autor)
    assert "Corregir propuesta" not in cliente.get(URL_MIS_PROPUESTAS).content.decode()
    devuelta = devuelta_de(autor)
    contenido = cliente.get(URL_MIS_PROPUESTAS).content.decode()
    assert contenido.count("Corregir propuesta") == 1
    assert url_corregir(devuelta) in contenido


def test_corregir_una_principal_explica_por_que_no_cambia_de_institucion() -> None:
    autor = crear_autor()
    principal = devuelta_de(autor)
    crear_problema(
        crear_autor("berta@ejemplo.cu"), estado=Estado.FUSIONADA.value, fusionado_en=principal
    )
    otra = crear_institucion("Otra universidad")
    respuesta = entrar(autor).post(url_corregir(principal), datos_post(institucion=otra.pk))
    assert respuesta.status_code == 200
    assert respuesta.context["formulario"].errors["institucion"] == [ERROR_INSTITUCION_CON_UNIDAS]
    principal.refresh_from_db()
    assert principal.estado == Estado.DEVUELTA
    assert principal.institucion != otra


def test_los_textos_del_usuario_salen_escapados() -> None:
    autor = crear_autor()
    crear_problema(autor, titulo="<script>alert(1)</script>", estado="devuelta", motivo="<b>x</b>")
    contenido = entrar(autor).get(URL_MIS_PROPUESTAS).content.decode()
    assert "<script>alert(1)</script>" not in contenido
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in contenido
    assert "<b>x</b>" not in contenido


def test_mis_propuestas_pagina_la_lista() -> None:
    autor = crear_autor()
    for numero in range(PROPUESTAS_POR_PAGINA + 1):
        crear_problema(autor, titulo=f"Propuesta número {numero:02d}")
    cliente = entrar(autor)
    primera = cliente.get(URL_MIS_PROPUESTAS).content.decode()
    segunda = cliente.get(f"{URL_MIS_PROPUESTAS}?pagina=2").content.decode()
    assert primera.count("propuesta__titulo") == PROPUESTAS_POR_PAGINA
    assert segunda.count("propuesta__titulo") == 1
    assert "Página 1 de 2" in primera
    assert "Anterior" in segunda
    assert "Siguiente" not in segunda


def test_una_pagina_inexistente_muestra_la_ultima() -> None:
    autor = crear_autor()
    crear_problema(autor, titulo="Única")
    assert "Única" in entrar(autor).get(f"{URL_MIS_PROPUESTAS}?pagina=99").content.decode()


# --- corregir ---


def test_corregir_reenvia_la_propuesta_a_revision(
    django_capture_on_commit_callbacks: Callable[..., Any],
) -> None:
    autor = crear_autor()
    problema = devuelta_de(autor)
    cliente = entrar(autor)
    with django_capture_on_commit_callbacks(execute=True):
        respuesta = cliente.post(
            url_corregir(problema), datos_post(titulo="Título corregido", anonimo="on")
        )
    assert respuesta.status_code == 302
    assert respuesta["Location"] == URL_MIS_PROPUESTAS
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE
    assert problema.motivo == ""
    assert problema.titulo == "Título corregido"
    assert problema.anonimo is True
    assert len(mail.outbox) == 1
    assert "corrección" in mail.outbox[0].subject
    assert MENSAJE_CORRECCION_ENVIADA in cliente.get(URL_MIS_PROPUESTAS).content.decode()


def test_corregir_con_error_conserva_el_estado_y_muestra_el_motivo() -> None:
    autor = crear_autor()
    problema = devuelta_de(autor)
    respuesta = entrar(autor).post(url_corregir(problema), datos_post(titulo=""))
    contenido = respuesta.content.decode()
    assert respuesta.status_code == 200
    assert "Este campo es obligatorio." in contenido
    assert MOTIVO in contenido
    problema.refresh_from_db()
    assert problema.estado == Estado.DEVUELTA


def test_corregir_quita_un_adjunto_marcado_y_agrega_otro(media_temporal: Path) -> None:
    autor = crear_autor()
    problema = devuelta_de(autor)
    viejo = Adjunto.objects.create(
        problema=problema, archivo=pdf("viejo.pdf"), nombre_original="viejo.pdf"
    )
    cliente = entrar(autor)
    assert "viejo.pdf" in cliente.get(url_corregir(problema)).content.decode()
    cliente.post(
        url_corregir(problema),
        {**datos_post(), "quitar": [viejo.pk], "adjuntos": [pdf("nuevo.pdf")]},
    )
    assert [a.nombre_original for a in problema.adjuntos.all()] == ["nuevo.pdf"]


def test_corregir_no_quita_adjuntos_de_otro_problema() -> None:
    autor = crear_autor()
    problema = devuelta_de(autor)
    ajeno = Adjunto.objects.create(
        problema=crear_problema(crear_autor("otro@ejemplo.cu")),
        archivo=pdf("ajeno.pdf"),
        nombre_original="ajeno.pdf",
    )
    respuesta = entrar(autor).post(url_corregir(problema), {**datos_post(), "quitar": [ajeno.pk]})
    assert respuesta.status_code == 200
    assert Adjunto.objects.filter(pk=ajeno.pk).exists()
    problema.refresh_from_db()
    assert problema.estado == Estado.DEVUELTA


# --- partes sugeridas ---


def test_proponer_ofrece_filas_para_sugerir_partes() -> None:
    contenido = entrar(crear_autor()).get(URL_PROPONER).content.decode()
    assert 'name="partes-TOTAL_FORMS"' in contenido
    assert 'name="partes-0-titulo"' in contenido
    assert "Partes (opcional)" in contenido


def test_proponer_guarda_las_partes_sugeridas() -> None:
    autor = crear_autor()
    respuesta = entrar(autor).post(
        URL_PROPONER,
        datos_post(
            **datos_partes(
                {"titulo": "Recolectar datos", "descripcion": "De campo", "nivel": ""},
                {"titulo": "Modelar", "nivel": "maestria"},
                {},
            )
        ),
    )
    assert respuesta.status_code == 302
    problema = Problema.objects.get()
    assert [(p.titulo, p.nivel, p.estado) for p in problema.partes.all()] == [
        ("Recolectar datos", "", "libre"),
        ("Modelar", "maestria", "libre"),
    ]


def test_una_parte_invalida_conserva_lo_escrito_y_no_crea_nada() -> None:
    respuesta = entrar(crear_autor()).post(
        URL_PROPONER,
        datos_post(titulo="Lo escrito", **datos_partes({"titulo": "", "nivel": "maestria"})),
    )
    assert respuesta.status_code == 200
    assert "Lo escrito" in respuesta.content.decode()
    assert not Problema.objects.exists()


def test_corregir_no_pide_partes() -> None:
    problema = devuelta_de(crear_autor())
    contenido = entrar(problema.autor).get(url_corregir(problema)).content.decode()
    assert "partes-TOTAL_FORMS" not in contenido
