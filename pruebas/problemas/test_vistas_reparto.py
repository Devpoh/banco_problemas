"""Reparto en pantalla: rol × URL, historial solo para el admin, anonimato y contadores."""

from datetime import timedelta

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from banco.cuentas.models import Usuario
from banco.cuentas.roles import Rol
from banco.problemas.flujo import PLAZO_REVISION_DIAS, Estado
from banco.problemas.models import Evento, Problema
from banco.problemas.servicios_reparto import ERROR_PROPIA
from banco.problemas.vistas_revision import MENSAJE_ASIGNADA
from pruebas.problemas.ayudas import (
    crear_admin,
    crear_asignado,
    crear_autor,
    crear_investigador,
    crear_problema,
)

pytestmark = pytest.mark.django_db
URL_COLA = "/revision/"


def entrar(usuario: Usuario) -> Client:
    cliente = Client()
    cliente.force_login(usuario, backend="django.contrib.auth.backends.ModelBackend")
    return cliente


def pagina(usuario: Usuario, url: str) -> str:
    return entrar(usuario).get(url).content.decode()


def ficha(problema: Problema) -> str:
    return reverse("revisar", args=[problema.pk])


def url_asignar(problema: Problema) -> str:
    return reverse("asignar", args=[problema.pk])


def test_anonimo_va_a_entrar_antes_de_asignar() -> None:
    problema = crear_problema(crear_autor())
    respuesta = Client().post(url_asignar(problema), {"destinatario": crear_admin().pk})
    assert respuesta.status_code == 302
    assert respuesta["Location"].startswith("/cuentas/login/")
    problema.refresh_from_db()
    assert problema.asignado is None


@pytest.mark.parametrize(
    ("quien", "codigo"),
    [
        (lambda: crear_autor("ajeno@ejemplo.cu"), 404),
        (crear_investigador, 404),
        (lambda: Usuario.objects.get(email="ana@ejemplo.cu"), 403),
    ],
)
def test_quien_no_es_admin_no_asigna(quien, codigo: int) -> None:  # type: ignore[no-untyped-def]
    problema = crear_problema(crear_autor())
    respuesta = entrar(quien()).post(url_asignar(problema), {"destinatario": crear_admin().pk})
    assert respuesta.status_code == codigo
    problema.refresh_from_db()
    assert problema.asignado is None


def colega_de(problema: Problema) -> Usuario:
    """Investigador de la misma institución a quien no le asignaron el problema."""
    return crear_autor("colega@ejemplo.cu", rol=Rol.INVESTIGADOR, institucion=problema.institucion)


@pytest.mark.parametrize("nombre", ["revisar", "devolver", "rechazar", "fusionar"])
def test_el_colega_sin_asignacion_no_decide_la_propuesta(nombre: str) -> None:
    problema = crear_asignado(crear_autor())
    respuesta = entrar(colega_de(problema)).post(reverse(nombre, args=[problema.pk]), {})
    assert respuesta.status_code == 404
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE


def test_el_colega_sin_asignacion_no_ve_la_propuesta() -> None:
    problema = crear_asignado(crear_autor())
    colega = colega_de(problema)
    assert entrar(colega).get(ficha(problema)).status_code == 404
    assert problema.titulo in pagina(problema.asignado, URL_COLA)
    assert problema.titulo not in pagina(colega, URL_COLA)


def test_el_investigador_asignado_tampoco_reparte() -> None:
    problema = crear_asignado(crear_autor())
    respuesta = entrar(crear_investigador()).post(
        url_asignar(problema), {"destinatario": crear_admin().pk}
    )
    assert respuesta.status_code == 403
    problema.refresh_from_db()
    assert problema.asignado == crear_investigador()


def test_asignar_no_se_hace_por_get() -> None:
    problema = crear_problema(crear_autor())
    assert entrar(crear_admin()).get(url_asignar(problema)).status_code == 405


def test_el_admin_asigna_y_vuelve_a_la_ficha() -> None:
    problema = crear_problema(crear_autor())
    respuesta = entrar(crear_admin()).post(
        url_asignar(problema), {"destinatario": crear_investigador().pk}, follow=True
    )
    assert respuesta.redirect_chain[-1][0] == ficha(problema)
    assert MENSAJE_ASIGNADA in [str(m) for m in respuesta.context["messages"]]
    problema.refresh_from_db()
    assert problema.asignado == crear_investigador()


def test_asignar_la_propia_avisa_y_deja_confirmar() -> None:
    investigador = crear_investigador()
    problema = crear_problema(investigador)
    cliente = entrar(crear_admin())
    aviso = cliente.post(url_asignar(problema), {"destinatario": investigador.pk})
    assert ERROR_PROPIA in aviso.content.decode()
    assert 'name="confirmar_propia"' in aviso.content.decode()
    problema.refresh_from_db()
    assert problema.asignado is None
    cliente.post(url_asignar(problema), {"destinatario": investigador.pk, "confirmar_propia": "on"})
    problema.refresh_from_db()
    assert problema.asignado == investigador


def test_el_historial_y_el_reparto_solo_los_ve_el_admin() -> None:
    problema = crear_asignado(crear_autor())
    de_admin = pagina(crear_admin(), ficha(problema))
    assert "titulo-historial" in de_admin
    assert "titulo-reparto" in de_admin
    del_investigador = pagina(crear_investigador(), ficha(problema))
    assert "titulo-historial" not in del_investigador
    assert "titulo-reparto" not in del_investigador


def test_el_historial_no_delata_a_un_autor_anonimo() -> None:
    autor = crear_autor("secreta@ejemplo.cu", first_name="Berta", last_name="Gómez")
    problema = crear_problema(autor, anonimo=True)
    Evento.objects.create(problema=problema, tipo=Evento.Tipo.CORREGIDA, actor=autor)
    contenido = pagina(crear_admin(), ficha(problema))
    assert "Corregida por el autor" in contenido
    assert "Berta" not in contenido
    assert autor.email not in contenido


def test_el_historial_dice_quien_a_quien_y_cuando() -> None:
    problema = crear_problema(crear_autor(first_name="Ana"))
    admin = crear_admin()
    Usuario.objects.filter(pk=admin.pk).update(first_name="Rosa")
    Evento.objects.create(
        problema=problema,
        tipo=Evento.Tipo.ASIGNADA,
        actor=admin,
        destinatario=crear_investigador(),
    )
    contenido = pagina(admin, ficha(problema))
    assert "<strong>Enviada</strong> por Ana" in contenido
    assert f"<strong>Asignada</strong> a {crear_investigador().email} · por Rosa" in contenido
    assert timezone.localtime(problema.creado).strftime("%d/%m/%Y %H:%M") in contenido


def test_la_cola_del_admin_muestra_a_quien_esta_asignada_y_las_atrasadas() -> None:
    vieja = crear_problema(crear_autor(), titulo="Vieja")
    hace_mucho = timezone.now() - timedelta(days=PLAZO_REVISION_DIAS + 1)
    Problema.objects.filter(pk=vieja.pk).update(creado=hace_mucho)
    contenido = pagina(crear_admin(), URL_COLA)
    assert "Sin asignar</span>" in contenido
    assert "Atrasada" in contenido
    assert "?bandeja=sin_asignar" in contenido


def test_una_propuesta_reciente_no_sale_atrasada() -> None:
    crear_problema(crear_autor())
    assert "Atrasada" not in pagina(crear_admin(), URL_COLA)


def test_el_investigador_no_tiene_bandeja_sin_asignar_ni_por_url() -> None:
    crear_problema(crear_autor(), titulo="Nadie la tiene")
    contenido = pagina(crear_investigador(), f"{URL_COLA}?bandeja=sin_asignar")
    assert "Nadie la tiene" not in contenido
    assert "?bandeja=sin_asignar" not in contenido


def test_la_campana_cuenta_lo_pendiente_de_cada_quien() -> None:
    crear_problema(crear_autor(), titulo="Sin repartir")
    crear_asignado(crear_autor("b@ejemplo.cu"))
    crear_asignado(crear_autor("c@ejemplo.cu"))
    del_admin = pagina(crear_admin(), "/")
    assert "1 sin asignar" in del_admin
    assert 'class="avisos__cuenta">1<' in del_admin
    del_investigador = pagina(crear_investigador(), "/")
    assert "2 por revisar" in del_investigador
    assert 'class="avisos__cuenta">2<' in del_investigador
    assert "sin asignar" not in del_investigador


def test_la_campana_de_un_miembro_no_cuenta_nada() -> None:
    autor = crear_autor()
    crear_problema(autor)
    contenido = pagina(autor, "/")
    assert "No tienes notificaciones nuevas" in contenido
    assert "avisos__cuenta" not in contenido
