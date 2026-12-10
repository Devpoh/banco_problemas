"""«Mi nombre»: quién entra, qué guarda y a dónde devuelve."""

from urllib.parse import urlencode

import pytest
from django.test import Client

from banco.cuentas.models import Usuario
from banco.cuentas.roles import Rol

URL = "/cuentas/nombre/"
CLAVE = "Clave-de-prueba-2026"
pytestmark = pytest.mark.django_db


def entrar(rol: Rol = Rol.MIEMBRO, **campos: str) -> tuple[Client, Usuario]:
    usuario = Usuario.objects.create_user(f"{rol.value}@ejemplo.cu", CLAVE, rol=rol, **campos)
    cliente = Client()
    cliente.force_login(usuario, backend="django.contrib.auth.backends.ModelBackend")
    return cliente, usuario


def nombre(**cambios: str) -> dict[str, str]:
    return {"first_name": "Íñigo", "last_name": "Núñez", **cambios}


def test_anonimo_va_a_entrar() -> None:
    respuesta = Client().get(URL)
    assert respuesta.status_code == 302
    assert respuesta["Location"].startswith("/cuentas/login/")


@pytest.mark.parametrize("rol", list(Rol))
def test_cada_rol_ve_su_nombre_actual(rol: Rol) -> None:
    cliente, _ = entrar(rol, first_name="Ñico", last_name="Pérez")
    contenido = cliente.get(URL).content.decode()
    assert 'value="Ñico"' in contenido
    assert 'value="Pérez"' in contenido


def test_guarda_solo_el_nombre_aunque_lleguen_otros_campos() -> None:
    cliente, usuario = entrar()
    datos = nombre(rol=Rol.ADMIN.value, email="otra@ejemplo.cu", is_superuser="on")
    respuesta = cliente.post(URL, datos, follow=True)
    usuario.refresh_from_db()
    assert (usuario.first_name, usuario.last_name) == ("Íñigo", "Núñez")
    assert (usuario.rol, usuario.email) == (Rol.MIEMBRO, "miembro@ejemplo.cu")
    assert not usuario.is_superuser
    assert respuesta.redirect_chain == [(URL, 302)]
    assert "Nombre guardado." in respuesta.content.decode()


def test_con_un_error_no_guarda_y_lo_dice() -> None:
    cliente, usuario = entrar()
    respuesta = cliente.post(URL, nombre(last_name=""))
    usuario.refresh_from_db()
    assert respuesta.status_code == 200
    assert "errorlist" in respuesta.content.decode()
    assert usuario.first_name == ""


def test_devuelve_a_donde_se_iba() -> None:
    cliente, _ = entrar()
    pagina = cliente.get(f"{URL}?{urlencode({'next': '/problemas/proponer/'})}")
    assert 'name="next" value="/problemas/proponer/"' in pagina.content.decode()
    respuesta = cliente.post(URL, nombre(next="/problemas/proponer/"))
    assert respuesta["Location"] == "/problemas/proponer/"


@pytest.mark.parametrize(
    "destino", ["https://malo.example/", "//malo.example/", "javascript:alert(1)"]
)
def test_no_devuelve_a_otro_sitio(destino: str) -> None:
    cliente, _ = entrar()
    assert "malo.example" not in cliente.get(f"{URL}?{urlencode({'next': destino})}").text
    assert cliente.post(URL, nombre(next=destino))["Location"] == URL


def test_un_destino_sin_barras_no_rompe_la_pagina() -> None:
    cliente, _ = entrar()
    assert cliente.post(URL, nombre(next="cualquier-cosa"))["Location"] == "cualquier-cosa"


def test_el_menu_de_la_cuenta_enlaza_a_mi_nombre() -> None:
    cliente, _ = entrar()
    assert f'href="{URL}"' in cliente.get("/").content.decode()


def test_sin_token_csrf_no_se_cambia() -> None:
    cliente, usuario = entrar()
    estricto = Client(enforce_csrf_checks=True)
    estricto.cookies = cliente.cookies
    assert estricto.post(URL, nombre()).status_code == 403
    usuario.refresh_from_db()
    assert usuario.first_name == ""
