"""Cola y pantalla de revisión: matriz rol × URL, privacidad y recorridos completos."""

from collections.abc import Callable
from typing import Any

import pytest
from django.core import mail
from django.test import Client
from django.urls import reverse

from banco.cuentas.models import Institucion, Usuario
from banco.cuentas.roles import Rol
from banco.problemas.consultas import FILAS_POR_PAGINA_COLA
from banco.problemas.flujo import ERROR_NIVEL, ERROR_PARTES, ERROR_TEMATICA, Estado
from banco.problemas.models import Nivel, Problema
from banco.problemas.vistas_revision import (
    MENSAJE_APROBADA,
    MENSAJE_DEVUELTA,
    MENSAJE_FUSIONADA,
    MENSAJE_GUARDADA,
    MENSAJE_RECHAZADA,
    MENSAJE_SEGUIMIENTO,
)
from pruebas.problemas.ayudas import (
    asignado_en_estado,
    crear_asignado,
    crear_autor,
    crear_institucion,
    crear_investigador,
    crear_parte,
    crear_tematica,
    datos_partes,
)

pytestmark = pytest.mark.django_db
URL_COLA = "/revision/"
NOMBRES_POST = ("devolver", "rechazar", "fusionar", "seguimiento")
NOMBRES_FICHA = ("revisar", *NOMBRES_POST)
CORREO_AUTOR = "autora-privada@ejemplo.cu"


def entrar(usuario: Usuario) -> Client:
    cliente = Client()
    cliente.force_login(usuario, backend="django.contrib.auth.backends.ModelBackend")
    return cliente


def investigador(institucion: Institucion | None = None) -> Usuario:
    return crear_investigador(institucion)


def ajeno() -> Usuario:
    return investigador(crear_institucion("Otra universidad"))


def url(nombre: str, problema: Problema) -> str:
    return reverse(nombre, args=[problema.pk])


def datos_edicion(**cambios: Any) -> dict[str, Any]:
    datos: dict[str, Any] = {
        "titulo": "Título revisado",
        "descripcion": "Descripción revisada",
        "justificacion": "Impacto revisado",
        "palabras_clave": "revisión",
        "entidad_beneficiaria": "Ministerio",
        "proyecto": "",
        "tematicas": [crear_tematica().pk],
        **datos_partes({"titulo": "Una parte", "nivel": Nivel.MAESTRIA.value}),
    }
    return {**datos, **cambios}


def mensajes(respuesta: Any) -> list[str]:
    return [str(mensaje) for mensaje in respuesta.context["messages"]]


# --- matriz rol × URL ---


def test_anonimo_va_a_entrar_antes_de_la_cola() -> None:
    respuesta = Client().get(URL_COLA)
    assert respuesta.status_code == 302
    assert respuesta["Location"].startswith("/cuentas/login/")


@pytest.mark.parametrize("nombre", NOMBRES_FICHA)
def test_anonimo_va_a_entrar_antes_de_cada_decision(nombre: str) -> None:
    problema = crear_asignado(crear_autor())
    respuesta = Client().post(url(nombre, problema), {"destino": "disponible"})
    assert respuesta.status_code == 302
    assert respuesta["Location"].startswith("/cuentas/login/")
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE


def test_miembro_no_entra_a_la_cola() -> None:
    assert entrar(crear_autor()).get(URL_COLA).status_code == 403


@pytest.mark.parametrize("rol", [Rol.INVESTIGADOR, Rol.ADMIN])
def test_investigador_y_admin_entran_a_la_cola(rol: Rol) -> None:
    usuario = crear_autor("revisor@ejemplo.cu", rol=rol)
    assert entrar(usuario).get(URL_COLA).status_code == 200


@pytest.mark.parametrize("nombre", NOMBRES_FICHA)
def test_miembro_ajeno_no_sabe_que_existe_una_propuesta_privada(nombre: str) -> None:
    problema = crear_asignado(crear_autor(CORREO_AUTOR))
    cliente = entrar(crear_autor("otro@ejemplo.cu"))
    assert cliente.post(url(nombre, problema), {}).status_code == 404
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE


@pytest.mark.parametrize("nombre", NOMBRES_FICHA)
def test_investigador_de_otra_institucion_no_sabe_que_existe(nombre: str) -> None:
    problema = crear_asignado(crear_autor())
    assert entrar(ajeno()).post(url(nombre, problema), {}).status_code == 404


@pytest.mark.parametrize("nombre", NOMBRES_FICHA)
def test_el_autor_miembro_no_decide_sobre_su_propuesta(nombre: str) -> None:
    autor = crear_autor()
    problema = crear_asignado(autor)
    respuesta = entrar(autor).post(url(nombre, problema), {"destino": "disponible"})
    assert respuesta.status_code == 403
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE


@pytest.mark.parametrize("nombre", NOMBRES_FICHA)
def test_investigador_de_otra_institucion_no_toca_lo_publicado(nombre: str) -> None:
    problema = asignado_en_estado(crear_autor(), "disponible")
    respuesta = entrar(ajeno()).post(url(nombre, problema), {"destino": "en_desarrollo"})
    assert respuesta.status_code == 403
    problema.refresh_from_db()
    assert problema.estado == Estado.DISPONIBLE


@pytest.mark.parametrize("nombre", NOMBRES_POST)
def test_las_decisiones_no_se_toman_por_get(nombre: str) -> None:
    problema = crear_asignado(crear_autor())
    assert entrar(investigador()).get(url(nombre, problema)).status_code == 405


def test_un_problema_inexistente_responde_404() -> None:
    assert entrar(investigador()).get("/revision/999999/").status_code == 404


def test_admin_abre_una_propuesta_de_otra_institucion() -> None:
    problema = crear_asignado(crear_autor(), institucion=crear_institucion("Otra universidad"))
    admin = crear_autor("admin@ejemplo.cu", rol=Rol.ADMIN)
    assert entrar(admin).get(url("revisar", problema)).status_code == 200


# --- menú, cola y privacidad ---


@pytest.mark.parametrize(
    ("rol", "aparece"), [(Rol.MIEMBRO, False), (Rol.INVESTIGADOR, True), (Rol.ADMIN, True)]
)
def test_el_menu_ofrece_revisar_solo_a_quien_puede(rol: Rol, aparece: bool) -> None:
    usuario = crear_autor("persona@ejemplo.cu", rol=rol)
    contenido = entrar(usuario).get("/problemas/mis-propuestas/").content.decode()
    assert ("Revisar propuestas" in contenido) is aparece


def test_la_cola_no_muestra_propuestas_de_otra_institucion() -> None:
    propia = crear_institucion()
    autor = crear_autor()
    crear_asignado(autor, titulo="De mi institución", institucion=propia)
    crear_asignado(autor, titulo="Secreto ajeno", institucion=crear_institucion("Otra"))
    contenido = entrar(investigador(propia)).get(URL_COLA).content.decode()
    assert "De mi institución" in contenido
    assert "Secreto ajeno" not in contenido


def test_la_cola_dice_sobre_que_institucion_se_trabaja() -> None:
    propia = crear_institucion()
    assert propia.nombre in entrar(investigador(propia)).get(URL_COLA).content.decode()
    admin = crear_autor("admin@ejemplo.cu", rol=Rol.ADMIN)
    assert "todas las instituciones" in entrar(admin).get(URL_COLA).content.decode()


def test_la_bandeja_se_elige_por_la_url() -> None:
    autor = crear_autor()
    crear_asignado(autor, titulo="Sigue pendiente")
    asignado_en_estado(autor, "disponible", titulo="Ya publicada")
    contenido = entrar(investigador()).get(URL_COLA, {"bandeja": "publicadas"}).content.decode()
    assert "Ya publicada" in contenido
    assert "Sigue pendiente" not in contenido
    assert 'href="?bandeja=publicadas" aria-current="page"' in contenido


def test_una_bandeja_inventada_abre_las_pendientes() -> None:
    crear_asignado(crear_autor(), titulo="Sigue pendiente")
    respuesta = entrar(investigador()).get(URL_COLA, {"bandeja": "inventada"})
    assert respuesta.status_code == 200
    assert "Sigue pendiente" in respuesta.content.decode()


def test_la_cola_vacia_explica_y_ofrece_seguir() -> None:
    cliente = entrar(investigador())
    assert "No hay propuestas esperando revisión." in cliente.get(URL_COLA).content.decode()
    contenido = cliente.get(URL_COLA, {"bandeja": "cerradas"}).content.decode()
    assert "No hay propuestas rechazadas ni fusionadas." in contenido
    assert "Ver las pendientes" in contenido


def test_la_paginacion_conserva_la_bandeja() -> None:
    autor = crear_autor()
    for numero in range(FILAS_POR_PAGINA_COLA + 1):
        asignado_en_estado(autor, "disponible", titulo=f"Publicada {numero}")
    contenido = entrar(investigador()).get(URL_COLA, {"bandeja": "publicadas"}).content.decode()
    assert "?bandeja=publicadas&amp;pagina=2" in contenido


def test_la_ficha_nunca_muestra_el_correo_del_autor() -> None:
    problema = crear_asignado(crear_autor(CORREO_AUTOR, first_name="Ana", last_name="Pérez"))
    contenido = entrar(investigador()).get(url("revisar", problema)).content.decode()
    assert "Ana Pérez" in contenido
    assert CORREO_AUTOR not in contenido


def test_la_ficha_respeta_el_anonimato_ante_el_revisor() -> None:
    autor = crear_autor(CORREO_AUTOR, first_name="Ana", last_name="Pérez")
    problema = crear_asignado(autor, anonimo=True)
    unida = crear_asignado(
        crear_autor("berta@ejemplo.cu", first_name="Berta", last_name="Gómez"),
        anonimo=True,
        estado=Estado.FUSIONADA,
        fusionado_en=problema,
    )
    contenido = entrar(investigador()).get(url("revisar", problema)).content.decode()
    assert "Anónimo" in contenido
    assert "Ana Pérez" not in contenido
    assert "Berta Gómez" not in contenido
    assert unida.titulo in contenido


def test_un_titulo_con_html_se_muestra_escapado() -> None:
    problema = crear_asignado(crear_autor(), titulo="<script>alert(1)</script>")
    cliente = entrar(investigador())
    for pagina in (URL_COLA, url("revisar", problema)):
        contenido = cliente.get(pagina).content.decode()
        assert "<script>alert(1)" not in contenido
        assert "&lt;script&gt;" in contenido


@pytest.mark.parametrize(
    ("estado", "visibles", "ocultos"),
    [
        ("pendiente", ["Guardar y aprobar", "Rechazar propuesta"], ["Marcar en desarrollo"]),
        ("disponible", ["Guardar cambios", "Marcar en desarrollo"], ["Guardar y aprobar"]),
        ("en_desarrollo", ["Volver a disponible", "Marcar como resuelto"], ["Guardar y aprobar"]),
        ("devuelta", ["Esperando la corrección"], ["Guardar cambios", "no admite más"]),
        ("rechazada", ["no admite más decisiones"], ["Guardar cambios", "Rechazar propuesta"]),
        ("fusionada", ["Se unió a", "no admite más"], ["Guardar cambios", "Guardar y aprobar"]),
    ],
)
def test_cada_estado_ofrece_solo_sus_acciones(
    estado: str, visibles: list[str], ocultos: list[str]
) -> None:
    problema = asignado_en_estado(crear_autor(), estado)
    contenido = entrar(investigador()).get(url("revisar", problema)).content.decode()
    assert all(texto in contenido for texto in visibles)
    assert not any(texto in contenido for texto in ocultos)


# --- recorridos ---


def test_guardar_cambios_no_publica() -> None:
    problema = crear_asignado(crear_autor())
    respuesta = entrar(investigador()).post(url("revisar", problema), datos_edicion(), follow=True)
    assert MENSAJE_GUARDADA in mensajes(respuesta)
    problema.refresh_from_db()
    assert problema.titulo == "Título revisado"
    assert problema.estado == Estado.PENDIENTE
    assert respuesta.redirect_chain[-1][0] == url("revisar", problema)


def test_guardar_y_aprobar_publica_avisa_y_vuelve_a_la_cola(
    django_capture_on_commit_callbacks: Callable[..., Any],
) -> None:
    autor = crear_autor()
    problema = crear_asignado(autor)
    cliente = entrar(investigador())
    with django_capture_on_commit_callbacks(execute=True):
        respuesta = cliente.post(url("revisar", problema), datos_edicion(aprobar="1"), follow=True)
    assert MENSAJE_APROBADA in mensajes(respuesta)
    assert respuesta.redirect_chain[-1][0] == URL_COLA
    problema.refresh_from_db()
    assert problema.estado == Estado.DISPONIBLE
    assert problema.niveles == ["Maestría"]
    assert [correo.to for correo in mail.outbox] == [[autor.email]]
    assert "/problemas/mis-propuestas/" in mail.outbox[0].body


def test_aprobar_sin_tematicas_conserva_lo_escrito_y_explica() -> None:
    problema = crear_asignado(crear_autor())
    respuesta = entrar(investigador()).post(
        url("revisar", problema), datos_edicion(tematicas=[], aprobar="1")
    )
    contenido = respuesta.content.decode()
    assert respuesta.status_code == 200
    assert ERROR_TEMATICA in contenido
    assert "Título revisado" in contenido
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE
    assert problema.titulo == "Detección de años atípicos"
    assert not problema.partes.exists()


def test_un_envio_invalido_no_cambia_el_titulo_de_la_ficha() -> None:
    problema = crear_asignado(crear_autor())
    respuesta = entrar(investigador()).post(
        url("revisar", problema), datos_edicion(titulo="Otro título", descripcion="")
    )
    assert respuesta.status_code == 200
    assert respuesta.context["problema"].titulo == "Detección de años atípicos"
    assert respuesta.context["edicion"].errors["descripcion"]


def test_devolver_exige_motivo_y_lo_guarda() -> None:
    problema = crear_asignado(crear_autor())
    cliente = entrar(investigador())
    vacio = cliente.post(url("devolver", problema), {"devolver-motivo": "   "})
    assert vacio.status_code == 200
    assert vacio.context["devolver"].errors["motivo"]
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE
    respuesta = cliente.post(
        url("devolver", problema), {"devolver-motivo": "Falta el año"}, follow=True
    )
    assert MENSAJE_DEVUELTA in mensajes(respuesta)
    problema.refresh_from_db()
    assert problema.estado == Estado.DEVUELTA
    assert problema.motivo == "Falta el año"


def test_rechazar_sin_confirmar_no_cambia_nada() -> None:
    problema = crear_asignado(crear_autor())
    respuesta = entrar(investigador()).post(
        url("rechazar", problema), {"rechazar-motivo": "Duplicado"}
    )
    assert respuesta.status_code == 200
    assert respuesta.context["rechazar"].errors["confirmar"]
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE


def test_rechazar_con_motivo_y_confirmacion() -> None:
    problema = crear_asignado(crear_autor())
    respuesta = entrar(investigador()).post(
        url("rechazar", problema),
        {"rechazar-motivo": "Duplicado", "rechazar-confirmar": "on"},
        follow=True,
    )
    assert MENSAJE_RECHAZADA in mensajes(respuesta)
    problema.refresh_from_db()
    assert problema.estado == Estado.RECHAZADA


def test_fusionar_sin_confirmar_no_cambia_nada() -> None:
    problema = crear_asignado(crear_autor())
    principal = crear_asignado(crear_autor("berta@ejemplo.cu"))
    respuesta = entrar(investigador()).post(
        url("fusionar", problema), {"fusion-principal": principal.pk}
    )
    assert respuesta.status_code == 200
    assert respuesta.context["fusion"].errors["confirmar"]
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE


def test_fusionar_enlaza_con_la_principal() -> None:
    problema = crear_asignado(crear_autor())
    principal = crear_asignado(crear_autor("berta@ejemplo.cu"))
    respuesta = entrar(investigador()).post(
        url("fusionar", problema),
        {"fusion-principal": principal.pk, "fusion-confirmar": "on"},
        follow=True,
    )
    assert MENSAJE_FUSIONADA in mensajes(respuesta)
    problema.refresh_from_db()
    assert problema.fusionado_en == principal


def test_no_se_fusiona_con_una_principal_de_otra_institucion() -> None:
    problema = crear_asignado(crear_autor())
    otra = crear_institucion("Otra universidad")
    principal = crear_asignado(crear_autor("berta@ejemplo.cu"), institucion=otra)
    admin = crear_autor("admin@ejemplo.cu", rol=Rol.ADMIN)
    respuesta = entrar(admin).post(
        url("fusionar", problema),
        {"fusion-principal": principal.pk, "fusion-confirmar": "on"},
    )
    assert respuesta.status_code == 200
    assert respuesta.context["fusion"].errors["principal"]
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE


def test_sin_otra_propuesta_abierta_lo_explica() -> None:
    problema = crear_asignado(crear_autor())
    contenido = entrar(investigador()).get(url("revisar", problema)).content.decode()
    assert "No hay otra propuesta abierta" in contenido
    assert "Fusionar propuesta" not in contenido


def test_cambiar_seguimiento_vuelve_a_la_ficha() -> None:
    problema = asignado_en_estado(crear_autor(), "disponible")
    respuesta = entrar(investigador()).post(
        url("seguimiento", problema), {"destino": "en_desarrollo"}, follow=True
    )
    assert MENSAJE_SEGUIMIENTO in mensajes(respuesta)
    assert respuesta.redirect_chain[-1][0] == url("revisar", problema)
    problema.refresh_from_db()
    assert problema.estado == Estado.EN_DESARROLLO


@pytest.mark.parametrize("destino", ["resuelto", "pendiente", "", "inventado"])
def test_un_seguimiento_no_permitido_se_explica_y_no_cambia(destino: str) -> None:
    problema = asignado_en_estado(crear_autor(), "disponible")
    respuesta = entrar(investigador()).post(
        url("seguimiento", problema), {"destino": destino}, follow=True
    )
    assert any("no admite ese cambio" in texto for texto in mensajes(respuesta))
    problema.refresh_from_db()
    assert problema.estado == Estado.DISPONIBLE


def test_el_seguimiento_no_aprueba_una_pendiente_desde_la_url() -> None:
    problema = crear_asignado(crear_autor(), nivel=Nivel.MAESTRIA)
    problema.tematicas.add(crear_tematica())
    entrar(investigador()).post(url("seguimiento", problema), {"destino": "disponible"})
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE


def test_editar_algo_cerrado_por_post_se_explica_y_no_cambia() -> None:
    problema = asignado_en_estado(crear_autor(), "rechazada")
    respuesta = entrar(investigador()).post(url("revisar", problema), datos_edicion())
    assert respuesta.status_code == 200
    assert "ya no se puede editar" in respuesta.content.decode()
    problema.refresh_from_db()
    assert problema.titulo == "Detección de años atípicos"


def test_buscar_principal_filtra_y_abre_la_seccion() -> None:
    problema = crear_asignado(crear_autor())
    autor = crear_autor("berta@ejemplo.cu")
    crear_asignado(autor, titulo="Radar costero")
    crear_asignado(autor, titulo="Otra cosa")
    contenido = (
        entrar(investigador()).get(url("revisar", problema), {"buscar": " radar "}).content.decode()
    )
    assert "Radar costero (Pendiente)" in contenido
    assert "Otra cosa (Pendiente)" not in contenido
    assert '<details id="fusionar" open>' in contenido


def test_buscar_sin_coincidencias_lo_dice_con_el_texto_escapado() -> None:
    problema = crear_asignado(crear_autor())
    crear_asignado(crear_autor("berta@ejemplo.cu"), titulo="Radar costero")
    contenido = (
        entrar(investigador())
        .get(url("revisar", problema), {"buscar": "<b>nada</b>"})
        .content.decode()
    )
    assert "Ninguna propuesta abierta coincide" in contenido
    assert "<b>nada</b>" not in contenido


def test_buscar_con_un_caracter_nulo_no_rompe_la_pagina() -> None:
    problema = crear_asignado(crear_autor())
    crear_asignado(crear_autor("berta@ejemplo.cu"), titulo="Radar costero")
    respuesta = entrar(investigador()).get(url("revisar", problema), {"buscar": "Ra\x00dar"})
    assert respuesta.status_code == 200
    assert "Radar costero (Pendiente)" in respuesta.content.decode()


def test_un_error_al_fusionar_conserva_la_busqueda() -> None:
    problema = crear_asignado(crear_autor())
    buscada = crear_asignado(crear_autor("berta@ejemplo.cu"), titulo="Radar costero")
    crear_asignado(crear_autor("carla@ejemplo.cu"), titulo="Otra cosa")
    respuesta = entrar(investigador()).post(
        url("fusionar", problema), {"fusion-principal": buscada.pk, "buscar": "radar"}
    )
    contenido = respuesta.content.decode()
    assert respuesta.context["fusion"].errors["confirmar"]
    assert "Radar costero (Pendiente)" in contenido
    assert "Otra cosa (Pendiente)" not in contenido


def test_sin_tematicas_el_investigador_sabe_a_quien_pedirlas() -> None:
    problema = crear_asignado(crear_autor())
    contenido = entrar(investigador()).get(url("revisar", problema)).content.decode()
    assert "Pide a un administrador" in contenido
    assert "/admin/problemas/tematica/add/" not in contenido


def test_sin_tematicas_el_admin_puede_crearlas() -> None:
    problema = crear_asignado(crear_autor())
    admin = crear_autor("admin@ejemplo.cu", rol=Rol.ADMIN)
    contenido = entrar(admin).get(url("revisar", problema)).content.decode()
    assert "/admin/problemas/tematica/add/" in contenido


def test_con_tematicas_no_se_avisa_que_faltan() -> None:
    problema = crear_asignado(crear_autor())
    crear_tematica()
    contenido = entrar(investigador()).get(url("revisar", problema)).content.decode()
    assert "Todavía no hay temáticas" not in contenido


# --- partes ---


def tras(contenido: str, campo: str) -> str:  # el valor inicial va tras el campo
    return contenido.split(f'name="{campo}"')[1][:300]


def test_la_ficha_sin_partes_ofrece_la_primera_con_el_titulo_del_problema() -> None:
    problema = crear_asignado(crear_autor(), titulo="Predicción de apagones")
    contenido = entrar(investigador()).get(url("revisar", problema)).content.decode()
    assert 'name="partes-0-titulo"' in contenido
    assert 'value="Predicción de apagones"' in tras(contenido, "partes-0-titulo")
    assert (
        'value="Predicción de apagones"' not in contenido.split('name="partes-1-titulo"')[1][:300]
    )


def test_la_ficha_con_partes_las_muestra_y_no_repite_el_titulo() -> None:
    problema = crear_asignado(crear_autor(), titulo="Predicción de apagones")
    crear_parte(problema, titulo="Datos históricos")
    contenido = entrar(investigador()).get(url("revisar", problema)).content.decode()
    assert 'value="Datos históricos"' in contenido
    assert (
        'value="Predicción de apagones"' not in contenido.split('name="partes-1-titulo"')[1][:300]
    )


def test_una_ficha_cerrada_lista_sus_partes_sin_formulario() -> None:
    problema = asignado_en_estado(crear_autor(), "rechazada")
    crear_parte(problema, titulo="Parte cerrada", nivel="doctorado")
    contenido = entrar(investigador()).get(url("revisar", problema)).content.decode()
    assert "Parte cerrada" in contenido
    assert "partes-0-titulo" not in contenido


@pytest.mark.parametrize(
    ("filas", "error", "escrito"),
    [
        ([], ERROR_PARTES, "Título revisado"),
        ([{"titulo": "Sin nivel aún", "nivel": ""}], ERROR_NIVEL, "Sin nivel aún"),
    ],
)
def test_aprobar_con_partes_incompletas_explica_y_conserva_lo_escrito(
    filas: list[dict[str, str]], error: str, escrito: str
) -> None:
    problema = crear_asignado(crear_autor())
    respuesta = entrar(investigador()).post(
        url("revisar", problema), datos_edicion(aprobar="1", **datos_partes(*filas))
    )
    contenido = respuesta.content.decode()
    assert respuesta.status_code == 200
    assert error in contenido
    assert escrito in contenido
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE
    assert not problema.partes.exists()


def test_borrar_una_parte_con_tesis_se_explica_y_no_cambia_nada() -> None:
    problema = asignado_en_estado(crear_autor(), "disponible")
    parte = problema.partes.get()
    problema.partes.update(estado="en_desarrollo")
    respuesta = entrar(investigador()).post(
        url("revisar", problema),
        datos_edicion(
            **datos_partes(
                {"id": parte.pk, "problema": problema.pk, "titulo": parte.titulo, "DELETE": "on"},
                iniciales=1,
            )
        ),
    )
    assert respuesta.status_code == 200
    assert "Solo se borra una parte libre" in respuesta.content.decode()
    assert problema.partes.count() == 1


def test_sin_los_datos_del_formulario_de_partes_no_hay_error_de_servidor() -> None:
    problema = crear_asignado(crear_autor())
    datos = {k: v for k, v in datos_edicion().items() if not k.startswith("partes-")}
    assert entrar(investigador()).post(url("revisar", problema), datos).status_code == 200
    assert Problema.objects.get(pk=problema.pk).titulo == "Detección de años atípicos"
