"""Matriz rol × URL del panel: temáticas y proyectos se gestionan, problemas solo se leen."""

import pytest
from django.test import Client

from banco.cuentas.models import Institucion, Usuario
from banco.cuentas.roles import Rol
from banco.problemas.models import Problema, Proyecto, Tematica

pytestmark = pytest.mark.django_db
CLAVE = "Clave-de-prueba-2026"
CORREO_AUTOR = "autor-privado@ejemplo.cu"
URLS_DE_LISTA = (
    "/admin/problemas/problema/",
    "/admin/problemas/tematica/",
    "/admin/problemas/proyecto/",
)


def cliente_con_rol(rol: Rol) -> Client:
    cliente = Client()
    cliente.force_login(
        Usuario.objects.create_user(f"{rol.value}@ejemplo.cu", CLAVE, rol=rol),
        backend="django.contrib.auth.backends.ModelBackend",
    )
    return cliente


def crear_problema() -> Problema:
    autor = Usuario.objects.create_user(CORREO_AUTOR, CLAVE, first_name="Ana")
    return Problema.objects.create(
        titulo="Detección de años atípicos",
        descripcion="Descripción",
        justificacion="Impacto",
        palabras_clave="datos",
        entidad_beneficiaria="UCI",
        institucion=autor.institucion,
        autor=autor,
    )


@pytest.mark.parametrize("url", URLS_DE_LISTA)
def test_anonimo_no_entra(url: str) -> None:
    respuesta = Client().get(url)
    assert respuesta.status_code == 302
    assert "/admin/login/" in respuesta["Location"]


@pytest.mark.parametrize("url", URLS_DE_LISTA)
@pytest.mark.parametrize("rol", [Rol.MIEMBRO, Rol.INVESTIGADOR])
def test_rol_sin_permiso_no_entra(rol: Rol, url: str) -> None:
    respuesta = cliente_con_rol(rol).get(url)
    assert respuesta.status_code == 302
    assert "/admin/login/" in respuesta["Location"]


@pytest.mark.parametrize("url", URLS_DE_LISTA)
def test_admin_abre_las_listas(url: str) -> None:
    assert cliente_con_rol(Rol.ADMIN).get(url).status_code == 200


def test_admin_lee_un_problema_sin_ver_el_correo_del_autor() -> None:
    problema = crear_problema()
    respuesta = cliente_con_rol(Rol.ADMIN).get(f"/admin/problemas/problema/{problema.pk}/change/")
    contenido = respuesta.content.decode()
    assert respuesta.status_code == 200
    assert "Detección de años atípicos" in contenido
    assert CORREO_AUTOR not in contenido


def test_admin_no_crea_problemas_desde_el_panel() -> None:
    cliente = cliente_con_rol(Rol.ADMIN)
    assert cliente.get("/admin/problemas/problema/add/").status_code == 403
    assert cliente.post("/admin/problemas/problema/add/", {"titulo": "x"}).status_code == 403
    assert not Problema.objects.exists()


def test_admin_no_cambia_el_estado_desde_el_panel() -> None:
    problema = crear_problema()
    respuesta = cliente_con_rol(Rol.ADMIN).post(
        f"/admin/problemas/problema/{problema.pk}/change/",
        {"titulo": "Cambiado", "estado": "disponible", "nivel": "maestria"},
    )
    assert respuesta.status_code == 403
    problema.refresh_from_db()
    assert problema.estado == "pendiente"
    assert problema.titulo == "Detección de años atípicos"


def test_admin_no_borra_problemas_desde_el_panel() -> None:
    problema = crear_problema()
    respuesta = cliente_con_rol(Rol.ADMIN).post(
        f"/admin/problemas/problema/{problema.pk}/delete/", {"post": "yes"}
    )
    assert respuesta.status_code == 403
    assert Problema.objects.filter(pk=problema.pk).exists()


def test_admin_crea_tematica_y_proyecto() -> None:
    cliente = cliente_con_rol(Rol.ADMIN)
    respuesta = cliente.post(
        "/admin/problemas/tematica/add/", {"nombre": "Señales", "slug": "senales"}
    )
    assert respuesta.status_code == 302
    tematica = Tematica.objects.get(slug="senales")
    institucion = Institucion.objects.create(nombre="UCI", siglas="UCI")
    respuesta = cliente.post(
        "/admin/problemas/proyecto/add/",
        {"nombre": "Radar", "tematica": tematica.pk, "institucion": institucion.pk},
    )
    assert respuesta.status_code == 302
    assert Proyecto.objects.filter(nombre="Radar", institucion=institucion).exists()
