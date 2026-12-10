"""Una cuenta sin nombre lo pone antes de proponer, corregir o solicitar una parte."""

from typing import Any
from urllib.parse import urlencode

import pytest
from allauth.account.models import EmailAddress
from django.test import Client

from banco.cuentas.models import Usuario
from banco.problemas.models import Parte, Problema, Solicitud
from pruebas.problemas.ayudas import crear_autor, crear_tesista, en_estado

pytestmark = pytest.mark.django_db

PROPONER = "/problemas/proponer/"


def sin_nombre(correo: str = "vieja@ejemplo.cu", **campos: Any) -> Usuario:
    """Una cuenta de antes de pedir el nombre al registrarse."""
    return crear_tesista(correo, **{"first_name": "", "last_name": "", **campos})


def entrar(usuario: Usuario) -> Client:
    cliente = Client()
    cliente.force_login(usuario, backend="django.contrib.auth.backends.ModelBackend")
    return cliente


def a_mi_nombre(destino: str) -> str:
    return f"/cuentas/nombre/?{urlencode({'next': destino})}"


def parte_libre() -> Parte:
    return en_estado(crear_autor("autora@ejemplo.cu"), "disponible").partes.get()


@pytest.mark.parametrize("campos", [{}, {"first_name": "Ana"}, {"last_name": "Pérez"}])
def test_proponer_sin_nombre_manda_a_ponerlo_y_lo_explica(campos: dict[str, str]) -> None:
    cliente = entrar(sin_nombre(**campos))
    respuesta = cliente.get(PROPONER)
    assert respuesta["Location"] == a_mi_nombre(PROPONER)
    pagina = cliente.get(respuesta["Location"]).content.decode()
    assert "Pon tu nombre y apellidos para poder proponer problemas." in pagina


def test_enviar_una_propuesta_sin_nombre_no_guarda_nada() -> None:
    respuesta = entrar(sin_nombre()).post(PROPONER, {"titulo": "Algo"})
    assert respuesta["Location"] == a_mi_nombre(PROPONER)
    assert not Problema.objects.exists()


def test_al_poner_el_nombre_ya_se_puede_proponer() -> None:
    cliente = entrar(sin_nombre())
    datos = {"first_name": "Ana", "last_name": "Pérez", "next": PROPONER}
    respuesta = cliente.post("/cuentas/nombre/", datos, follow=True)
    assert respuesta.redirect_chain == [(PROPONER, 302)]
    assert respuesta.status_code == 200


def test_corregir_sin_nombre_manda_a_ponerlo() -> None:
    autora = sin_nombre()
    problema = en_estado(autora, "devuelta")
    url = f"/problemas/{problema.pk}/corregir/"
    assert entrar(autora).get(url)["Location"] == a_mi_nombre(url)


def test_solicitar_sin_nombre_manda_a_ponerlo_y_no_crea_la_solicitud() -> None:
    parte = parte_libre()
    url = f"/partes/{parte.pk}/solicitar/"
    cliente = entrar(sin_nombre())
    assert cliente.get(url)["Location"] == a_mi_nombre(url)
    respuesta = cliente.post(url, {"titulo_tesis": "Mi tesis", "tutor": "Dra. Pérez"})
    assert respuesta["Location"] == a_mi_nombre(url)
    assert not Solicitud.objects.exists()


def test_sin_nombre_y_sin_confirmar_el_correo_primero_pide_el_nombre() -> None:
    cuenta = sin_nombre()
    EmailAddress.objects.filter(user=cuenta).update(verified=False)
    assert entrar(cuenta).get(PROPONER)["Location"] == a_mi_nombre(PROPONER)
