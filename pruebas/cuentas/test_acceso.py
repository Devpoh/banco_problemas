"""Registro con correo verificado y matriz rol × URL de la Fase 1."""

import re

import pytest
from django.core import mail
from django.core.cache import cache
from django.test import Client

from banco.cuentas.models import NOMBRE_COMUNIDAD_GENERAL, Usuario
from banco.cuentas.roles import Rol

CLAVE = "Clave-de-prueba-2026"
NOMBRE = {"first_name": "Íñigo", "last_name": "Núñez"}
URL_PANEL = "/admin/"
URLS_PUBLICAS = ("/", "/problemas/", "/cuentas/login/", "/cuentas/signup/")
pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def limites_de_allauth_limpios() -> None:
    # allauth guarda sus límites en caché: sin esto, un test frena el correo del siguiente.
    cache.clear()


def cliente_con_rol(rol: Rol) -> Client:
    cliente = Client()
    cliente.force_login(
        Usuario.objects.create_user(f"{rol.value}@ejemplo.cu", CLAVE, rol=rol),
        backend="django.contrib.auth.backends.ModelBackend",
    )
    return cliente


@pytest.mark.parametrize("url", URLS_PUBLICAS)
def test_anonimo_ve_las_paginas_publicas(url: str) -> None:
    respuesta = Client().get(url)
    assert respuesta.status_code == 200
    assert "Banco de problemas" in respuesta.content.decode()


def test_anonimo_no_entra_al_panel() -> None:
    respuesta = Client().get(URL_PANEL)
    assert respuesta.status_code == 302
    assert "/admin/login/" in respuesta["Location"]


@pytest.mark.parametrize("rol", [Rol.MIEMBRO, Rol.INVESTIGADOR])
def test_rol_sin_permiso_no_entra_al_panel(rol: Rol) -> None:
    respuesta = cliente_con_rol(rol).get(URL_PANEL)
    assert respuesta.status_code == 302
    assert "/admin/login/" in respuesta["Location"]


def test_admin_entra_al_panel() -> None:
    respuesta = cliente_con_rol(Rol.ADMIN).get(URL_PANEL)
    assert respuesta.status_code == 200
    assert "Instituciones" in respuesta.content.decode()


def test_panel_no_carga_el_tema_oscuro_ni_su_selector() -> None:
    contenido = cliente_con_rol(Rol.ADMIN).get(URL_PANEL).content.decode()
    assert "css/admin.css" in contenido
    for resto_del_tema in ("dark_mode.css", "theme.js", "theme-toggle"):
        assert resto_del_tema not in contenido


def test_login_del_panel_no_autentica_sin_pasar_por_allauth() -> None:
    Usuario.objects.create_superuser("admin@ejemplo.cu", CLAVE)
    cliente = Client()
    respuesta = cliente.post("/admin/login/", {"username": "admin@ejemplo.cu", "password": CLAVE})
    assert respuesta.status_code == 302
    assert "/cuentas/login/" in respuesta["Location"]
    assert "_auth_user_id" not in cliente.session


def test_admin_abre_alta_y_edicion_de_usuarios() -> None:
    cliente = cliente_con_rol(Rol.ADMIN)
    usuario = Usuario.objects.create_user("otra@ejemplo.cu", CLAVE)
    assert cliente.get("/admin/cuentas/usuario/add/").status_code == 200
    assert cliente.get(f"/admin/cuentas/usuario/{usuario.pk}/change/").status_code == 200


def test_admin_crea_usuario_desde_el_panel() -> None:
    cliente = cliente_con_rol(Rol.ADMIN)
    respuesta = cliente.post(
        "/admin/cuentas/usuario/add/",
        {
            "email": "Nueva@ejemplo.cu",
            "usable_password": "true",
            "password1": CLAVE,
            "password2": CLAVE,
            "rol": Rol.INVESTIGADOR.value,
        },
    )
    assert respuesta.status_code == 302
    usuario = Usuario.objects.get(email="nueva@ejemplo.cu")
    assert usuario.rol == Rol.INVESTIGADOR
    assert usuario.institucion.nombre == NOMBRE_COMUNIDAD_GENERAL


def test_registro_crea_miembro_y_envia_verificacion() -> None:
    respuesta = Client().post(
        "/cuentas/signup/",
        {**NOMBRE, "email": "nueva@ejemplo.cu", "password1": CLAVE, "password2": CLAVE},
    )
    assert respuesta.status_code == 302
    usuario = Usuario.objects.get(email="nueva@ejemplo.cu")
    assert usuario.rol == Rol.MIEMBRO
    assert (usuario.first_name, usuario.last_name) == ("Íñigo", "Núñez")
    assert usuario.institucion.nombre == NOMBRE_COMUNIDAD_GENERAL
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["nueva@ejemplo.cu"]


def test_registro_no_acepta_rol_desde_el_cliente() -> None:
    Client().post(
        "/cuentas/signup/",
        {
            **NOMBRE,
            "email": "nueva@ejemplo.cu",
            "password1": CLAVE,
            "password2": CLAVE,
            "rol": Rol.ADMIN.value,
            "is_staff": "on",
            "is_superuser": "on",
        },
    )
    usuario = Usuario.objects.get(email="nueva@ejemplo.cu")
    assert usuario.rol == Rol.MIEMBRO
    assert not usuario.is_staff
    assert not usuario.is_superuser


def test_recorrido_registro_verificacion_y_entrada() -> None:
    datos = {**NOMBRE, "email": "nueva@ejemplo.cu", "password1": CLAVE, "password2": CLAVE}
    Client().post("/cuentas/signup/", datos)
    enlace = re.search(r"/cuentas/confirm-email/[^/\s]+/", mail.outbox[0].body)
    assert enlace is not None

    assert Client().post(enlace.group()).status_code == 302

    cliente = Client()
    respuesta = cliente.post("/cuentas/login/", {"login": "nueva@ejemplo.cu", "password": CLAVE})
    assert respuesta.status_code == 302
    assert int(cliente.session["_auth_user_id"]) == Usuario.objects.get().pk


def test_no_inicia_sesion_sin_verificar_el_correo() -> None:
    cliente = Client()
    cliente.post(
        "/cuentas/signup/",
        {**NOMBRE, "email": "nueva@ejemplo.cu", "password1": CLAVE, "password2": CLAVE},
    )
    assert Usuario.objects.count() == 1
    otro = Client()
    otro.post("/cuentas/login/", {"login": "nueva@ejemplo.cu", "password": CLAVE})
    assert "_auth_user_id" not in cliente.session
    assert "_auth_user_id" not in otro.session


@pytest.mark.parametrize(
    "cambio", [{"first_name": ""}, {"last_name": "  "}, {"first_name": "ana@ejemplo.cu"}]
)
def test_no_se_registra_sin_nombre_y_apellidos(cambio: dict[str, str]) -> None:
    datos = {**NOMBRE, "email": "nueva@ejemplo.cu", "password1": CLAVE, "password2": CLAVE}
    respuesta = Client().post("/cuentas/signup/", {**datos, **cambio})
    assert respuesta.status_code == 200
    assert not Usuario.objects.exists()
    assert len(mail.outbox) == 0


def test_la_pantalla_de_registro_pide_el_nombre_antes_que_el_correo() -> None:
    contenido = Client().get("/cuentas/signup/").content.decode()
    posiciones = [contenido.index(f'name="{c}"') for c in ("first_name", "last_name", "email")]
    assert posiciones == sorted(posiciones)
