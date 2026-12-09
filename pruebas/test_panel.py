"""La interfaz guía al usuario: portada del portal, menú de cuenta y panel en lenguaje claro."""

import pytest
from django.test import Client

from banco.cuentas.models import Usuario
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
