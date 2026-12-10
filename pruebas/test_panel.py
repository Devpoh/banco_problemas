"""La interfaz guía al usuario: portada del portal, menú de cuenta y panel en lenguaje claro."""

import re

import pytest
from django.contrib.messages.constants import DEFAULT_LEVELS, ERROR, INFO, SUCCESS, WARNING
from django.contrib.messages.storage.base import Message
from django.template.loader import render_to_string
from django.test import Client

from banco.cuentas.models import Institucion, Usuario
from banco.cuentas.roles import Rol

pytestmark = pytest.mark.django_db
CLAVE = "Clave-de-prueba-2026"
LISTAS = (
    ("/admin/problemas/problema/", "Las propuestas de la comunidad"),
    ("/admin/problemas/tematica/", "Los temas que clasifican"),
    ("/admin/problemas/proyecto/", "Líneas de trabajo"),
    ("/admin/cuentas/usuario/", "El rol decide"),
    ("/admin/cuentas/institucion/", "Universidades y centros"),
)


def cliente_con_rol(rol: Rol) -> Client:
    cliente = Client()
    cliente.force_login(
        Usuario.objects.create_user(f"{rol.value}@ejemplo.cu", CLAVE, rol=rol, first_name="Ñico"),
        backend="django.contrib.auth.backends.ModelBackend",
    )
    return cliente


@pytest.mark.parametrize("seccion", ['id="perfiles"', 'id="niveles"', 'id="recorrido"'])
def test_portada_tiene_cada_seccion_de_su_menu(seccion: str) -> None:
    assert seccion in Client().get("/").content.decode()


def test_anonimo_ve_crear_cuenta_y_no_el_menu_de_cuenta() -> None:
    contenido = Client().get("/").content.decode()
    assert "/cuentas/signup/" in contenido
    assert "Mi cuenta" not in contenido


def test_miembro_ve_su_menu_sin_enlace_al_panel() -> None:
    contenido = cliente_con_rol(Rol.MIEMBRO).get("/").content.decode()
    assert "Mi cuenta" in contenido
    assert "Cerrar sesión" in contenido
    assert "/admin/" not in contenido


def test_admin_ve_el_enlace_al_panel_en_su_menu() -> None:
    assert "/admin/" in cliente_con_rol(Rol.ADMIN).get("/").content.decode()


def pintar_con_aviso(nivel: int) -> str:
    return render_to_string(
        "base.html",
        {"messages": [Message(nivel, "Texto del aviso")], "DEFAULT_MESSAGE_LEVELS": DEFAULT_LEVELS},
    )


def panel_abierto(contenido: str) -> bool:
    etiqueta = re.search(r'<details class="avisos"[^>]*>', contenido)
    assert etiqueta is not None
    return " open" in etiqueta.group()


def test_el_aviso_de_cerrar_sesion_va_en_la_cabecera_y_no_sobre_la_pagina() -> None:
    respuesta = cliente_con_rol(Rol.MIEMBRO).post("/cuentas/logout/", follow=True)
    cabecera, pagina = respuesta.content.decode().split("<main")
    assert "Ha cerrado sesión" in cabecera
    assert 'class="avisos__cuenta">1<' in cabecera
    assert "Ha cerrado sesión" not in pagina


@pytest.mark.parametrize(
    ("nivel", "abierto"), [(SUCCESS, False), (INFO, False), (WARNING, True), (ERROR, True)]
)
def test_solo_lo_urgente_abre_el_panel_de_avisos(nivel: int, abierto: bool) -> None:
    assert panel_abierto(pintar_con_aviso(nivel)) is abierto


def test_con_sesion_la_campana_esta_aunque_no_haya_avisos() -> None:
    contenido = cliente_con_rol(Rol.MIEMBRO).get("/").content.decode()
    assert "No tienes notificaciones nuevas" in contenido
    assert not panel_abierto(contenido)


def test_anonimo_sin_avisos_no_ve_la_campana() -> None:
    assert 'class="avisos"' not in Client().get("/").content.decode()


def test_portada_del_panel_lleva_a_cada_seccion() -> None:
    contenido = cliente_con_rol(Rol.ADMIN).get("/admin/").content.decode()
    assert "Hola, Ñico" in contenido
    for url, _ in LISTAS:
        assert f'href="{url}"' in contenido
    assert "Autenticación" not in contenido


@pytest.mark.parametrize(("url", "ayuda"), LISTAS)
def test_cada_lista_explica_para_que_sirve_y_marca_el_menu(url: str, ayuda: str) -> None:
    contenido = cliente_con_rol(Rol.ADMIN).get(url).content.decode()
    assert ayuda in contenido
    assert f'href="{url}" aria-current="page"' in contenido
    assert "action-toggle" not in contenido  # sin acciones masivas confusas ni borrado en lote


def test_lista_de_usuarios_nombra_la_institucion_con_tilde() -> None:
    contenido = cliente_con_rol(Rol.ADMIN).get("/admin/cuentas/usuario/").content.decode()
    assert "Institución" in contenido


def test_formulario_del_panel_tambien_explica_la_seccion() -> None:
    respuesta = cliente_con_rol(Rol.ADMIN).get("/admin/cuentas/institucion/add/")
    assert respuesta.status_code == 200
    assert "Universidades y centros" in respuesta.content.decode()


@pytest.mark.parametrize(
    "url",
    [
        "/admin/problemas/proyecto/add/",
        "/admin/cuentas/usuario/add/",
        "/admin/cuentas/usuario/{propio}/change/",
    ],
)
def test_los_desplegables_del_panel_no_salen_en_ingles(url: str) -> None:
    cliente = cliente_con_rol(Rol.ADMIN)

    contenido = cliente.get(url.format(propio=Usuario.objects.get().pk)).content.decode()

    assert "Select an option" not in contenido
    assert "Elige una opción</option>" in contenido


def test_borrar_algo_en_uso_lo_explica_en_espanol() -> None:
    cliente = cliente_con_rol(Rol.ADMIN)
    institucion = Usuario.objects.get().institucion

    respuesta = cliente.get(f"/admin/cuentas/institucion/{institucion.pk}/delete/")

    contenido = respuesta.content.decode()
    assert f"No se puede borrar «{institucion}» porque se está usando en:" in contenido
    assert "would require" not in contenido


def test_borrar_algo_libre_sigue_pidiendo_confirmacion() -> None:
    cliente = cliente_con_rol(Rol.ADMIN)
    libre = Institucion.objects.create(nombre="Sin uso", siglas="SU")

    contenido = cliente.get(f"/admin/cuentas/institucion/{libre.pk}/delete/").content.decode()

    assert "porque se está usando" not in contenido
    assert 'name="post"' in contenido
