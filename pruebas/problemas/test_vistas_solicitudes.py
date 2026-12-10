"""Solicitudes de tesis en pantalla: rol × URL, decidir por POST, privacidad y bandeja."""

from typing import Any

import pytest
from django.test import Client
from django.urls import reverse

from banco.cuentas.models import Usuario
from banco.problemas.flujo import (
    ERROR_BORRAR_CON_SOLICITUDES,
    EstadoParte,
    EstadoSolicitud,
)
from banco.problemas.models import Parte, Problema, Solicitud
from banco.problemas.servicios_solicitudes import ERROR_YA_SOLICITADA
from banco.problemas.vistas_solicitudes import (
    MENSAJE_ACEPTADA,
    MENSAJE_RECHAZADA,
    MENSAJE_SOLICITADA,
    MENSAJE_VERIFICAR,
)
from pruebas.problemas.ayudas import (
    asignado_en_estado,
    crear_admin,
    crear_autor,
    crear_institucion,
    crear_investigador,
    crear_parte,
    crear_solicitud,
    crear_tematica,
    crear_tesista,
    datos_partes,
    en_estado,
)

pytestmark = pytest.mark.django_db
CORREO_AUTOR = "autora-privada@ejemplo.cu"
CORREO_TESISTA = "tesista-privado@ejemplo.cu"
CORREO_OTRO = "otro-privado@ejemplo.cu"
TUTOR = "Dr. Tutor Reservado"
DATOS_TESIS = {"titulo_tesis": "Modelo para series", "tutor": TUTOR, "segundo_nombre": ""}


def entrar(usuario: Usuario | None) -> Client:
    cliente = Client()
    if usuario is not None:
        cliente.force_login(usuario, backend="django.contrib.auth.backends.ModelBackend")
    return cliente


def publicado(**campos: Any) -> tuple[Problema, Parte]:
    """Un problema publicado y asignado, con su única parte libre."""
    problema = asignado_en_estado(
        crear_autor(CORREO_AUTOR, first_name="Ana"), "disponible", **campos
    )
    return problema, problema.partes.get()


def mensajes(respuesta: Any) -> list[str]:
    return [str(mensaje) for mensaje in respuesta.context["messages"]]


def url_solicitar(parte: Parte) -> str:
    return reverse("solicitar_parte", args=[parte.pk])


def url_solicitudes(problema: Problema) -> str:
    return reverse("solicitudes_problema", args=[problema.pk])


# --- anónimos y cuentas sin verificar ---


def test_anonimo_va_a_entrar_en_cada_url_de_solicitudes() -> None:
    problema, parte = publicado()
    solicitud = crear_solicitud(parte, crear_tesista())
    urls = [
        url_solicitar(parte),
        url_solicitudes(problema),
        reverse("aceptar_solicitud", args=[solicitud.pk]),
        reverse("rechazar_solicitud", args=[solicitud.pk]),
    ]
    for url in urls:
        respuesta = Client().post(url, DATOS_TESIS)
        assert respuesta.status_code == 302
        assert respuesta["Location"].startswith("/cuentas/login/")
    assert Solicitud.objects.get().estado == EstadoSolicitud.PENDIENTE


def test_el_miembro_sin_verificar_va_a_confirmar_su_correo_y_no_solicita() -> None:
    _, parte = publicado()
    miembro = crear_autor("sin-verificar@ejemplo.cu")
    for respuesta in (
        entrar(miembro).get(url_solicitar(parte), follow=True),
        entrar(miembro).post(url_solicitar(parte), DATOS_TESIS, follow=True),
    ):
        assert respuesta.redirect_chain[0][0] == reverse("account_email")
        assert MENSAJE_VERIFICAR in mensajes(respuesta)
    assert not Solicitud.objects.exists()


# --- solicitar ---


def test_el_miembro_verificado_ve_el_formulario_de_la_parte() -> None:
    problema, parte = publicado()
    respuesta = entrar(crear_tesista(CORREO_TESISTA)).get(url_solicitar(parte))
    contenido = respuesta.content.decode()
    assert respuesta.status_code == 200
    assert parte.titulo in contenido
    assert problema.titulo in contenido
    assert CORREO_AUTOR not in contenido


def test_solicitar_crea_la_solicitud_y_lleva_a_mis_propuestas() -> None:
    _, parte = publicado()
    tesista = crear_tesista(CORREO_TESISTA)
    respuesta = entrar(tesista).post(url_solicitar(parte), DATOS_TESIS, follow=True)
    assert respuesta.redirect_chain[-1][0] == reverse("mis_propuestas")
    assert MENSAJE_SOLICITADA in mensajes(respuesta)
    solicitud = Solicitud.objects.get()
    assert (solicitud.parte_id, solicitud.solicitante_id) == (parte.pk, tesista.pk)
    assert (solicitud.titulo_tesis, solicitud.tutor) == ("Modelo para series", TUTOR)
    assert solicitud.estado == EstadoSolicitud.PENDIENTE


@pytest.mark.parametrize("vacio", ["titulo_tesis", "tutor"])
def test_sin_titulo_o_sin_tutor_se_explica_y_no_se_crea_nada(vacio: str) -> None:
    _, parte = publicado()
    respuesta = entrar(crear_tesista()).post(url_solicitar(parte), {**DATOS_TESIS, vacio: ""})
    assert respuesta.status_code == 200
    assert respuesta.context["formulario"].errors[vacio]
    assert not Solicitud.objects.exists()


def test_pedir_dos_veces_la_misma_parte_se_explica_en_pantalla() -> None:
    _, parte = publicado()
    tesista = crear_tesista()
    crear_solicitud(parte, tesista)
    respuesta = entrar(tesista).post(url_solicitar(parte), DATOS_TESIS)
    assert respuesta.status_code == 200
    assert ERROR_YA_SOLICITADA in respuesta.content.decode()
    assert Solicitud.objects.count() == 1


@pytest.mark.parametrize("estado", [EstadoParte.EN_DESARROLLO, EstadoParte.RESUELTA])
def test_una_parte_ocupada_se_avisa_antes_de_escribir(estado: EstadoParte) -> None:
    problema, parte = publicado()
    Parte.objects.filter(pk=parte.pk).update(estado=estado.value)
    respuesta = entrar(crear_tesista()).get(url_solicitar(parte), follow=True)
    assert respuesta.redirect_chain[-1][0] == reverse("detalle", args=[problema.pk])
    assert any("ya no está libre" in texto for texto in mensajes(respuesta))


@pytest.mark.parametrize("estado", ["pendiente", "devuelta", "rechazada"])
def test_nadie_solicita_una_parte_de_un_problema_no_publicado(estado: str) -> None:
    problema = en_estado(crear_autor(CORREO_AUTOR), estado)
    parte = crear_parte(problema, titulo="Parte privada")
    cliente = entrar(crear_tesista())
    assert cliente.get(url_solicitar(parte)).status_code == 404
    assert cliente.post(url_solicitar(parte), DATOS_TESIS).status_code == 404
    assert not Solicitud.objects.exists()


def test_una_parte_que_no_existe_es_404() -> None:
    assert entrar(crear_tesista()).get(reverse("solicitar_parte", args=[9999])).status_code == 404


# --- ver las solicitudes de un problema ---


@pytest.mark.parametrize(
    ("quien", "codigo"),
    [
        (lambda p: crear_tesista("ajeno@ejemplo.cu"), 403),
        (lambda p: crear_investigador(crear_institucion("Otra universidad")), 403),
        (lambda p: Usuario.objects.get(email=CORREO_AUTOR), 403),
        (lambda p: p.asignado, 200),
        (lambda p: crear_admin(), 200),
    ],
)
def test_quien_ve_las_solicitudes_de_un_problema(quien: Any, codigo: int) -> None:
    problema, parte = publicado()
    crear_solicitud(parte, crear_tesista(), titulo_tesis="Tesis visible")
    respuesta = entrar(quien(problema)).get(url_solicitudes(problema))
    assert respuesta.status_code == codigo
    assert ("Tesis visible" in respuesta.content.decode()) == (codigo == 200)


def test_el_investigador_de_la_institucion_sin_asignacion_no_ve_las_solicitudes() -> None:
    problema, _ = publicado()
    problema.asignado = None
    problema.save(update_fields=["asignado"])
    respuesta = entrar(crear_investigador(problema.institucion)).get(url_solicitudes(problema))
    assert respuesta.status_code == 403


def test_las_solicitudes_de_lo_no_publicado_no_existen_ni_para_el_admin() -> None:
    problema = en_estado(crear_autor(), "pendiente")
    assert entrar(crear_admin()).get(url_solicitudes(problema)).status_code == 404


def test_las_solicitudes_ofrecen_decidir_solo_lo_pendiente_de_una_parte_libre() -> None:
    problema, parte = publicado()
    pendiente = crear_solicitud(parte, crear_tesista())
    contenido = entrar(problema.asignado).get(url_solicitudes(problema)).content.decode()
    assert reverse("aceptar_solicitud", args=[pendiente.pk]) in contenido
    assert reverse("rechazar_solicitud", args=[pendiente.pk]) in contenido
    Parte.objects.filter(pk=parte.pk).update(estado=EstadoParte.EN_DESARROLLO.value)
    contenido = entrar(problema.asignado).get(url_solicitudes(problema)).content.decode()
    assert reverse("aceptar_solicitud", args=[pendiente.pk]) not in contenido


# --- decidir ---


def test_el_asignado_acepta_y_la_parte_queda_en_desarrollo() -> None:
    problema, parte = publicado()
    solicitud = crear_solicitud(parte, crear_tesista())
    url = reverse("aceptar_solicitud", args=[solicitud.pk])
    respuesta = entrar(problema.asignado).post(url, follow=True)
    assert respuesta.redirect_chain[-1][0] == url_solicitudes(problema)
    assert MENSAJE_ACEPTADA in mensajes(respuesta)
    solicitud.refresh_from_db()
    parte.refresh_from_db()
    assert solicitud.estado == EstadoSolicitud.ACEPTADA
    assert parte.estado == EstadoParte.EN_DESARROLLO


def test_el_admin_rechaza_aunque_no_sea_el_asignado() -> None:
    problema, parte = publicado()
    solicitud = crear_solicitud(parte, crear_tesista())
    url = reverse("rechazar_solicitud", args=[solicitud.pk])
    respuesta = entrar(crear_admin()).post(url, follow=True)
    assert MENSAJE_RECHAZADA in mensajes(respuesta)
    solicitud.refresh_from_db()
    parte.refresh_from_db()
    assert solicitud.estado == EstadoSolicitud.RECHAZADA
    assert parte.estado == EstadoParte.LIBRE
    assert respuesta.redirect_chain[-1][0] == url_solicitudes(problema)


@pytest.mark.parametrize("nombre", ["aceptar_solicitud", "rechazar_solicitud"])
def test_decidir_solo_admite_post(nombre: str) -> None:
    problema, parte = publicado()
    solicitud = crear_solicitud(parte, crear_tesista())
    respuesta = entrar(problema.asignado).get(reverse(nombre, args=[solicitud.pk]))
    assert respuesta.status_code == 405
    solicitud.refresh_from_db()
    assert solicitud.estado == EstadoSolicitud.PENDIENTE


@pytest.mark.parametrize("nombre", ["aceptar_solicitud", "rechazar_solicitud"])
@pytest.mark.parametrize(
    "quien",
    [
        lambda: crear_tesista("ajeno@ejemplo.cu"),
        lambda: crear_investigador(crear_institucion("Otra universidad")),
        lambda: Usuario.objects.get(email=CORREO_AUTOR),
    ],
)
def test_quien_no_revisa_el_problema_no_decide(nombre: str, quien: Any) -> None:
    _, parte = publicado()
    solicitud = crear_solicitud(parte, crear_tesista())
    respuesta = entrar(quien()).post(reverse(nombre, args=[solicitud.pk]))
    assert respuesta.status_code == 403
    solicitud.refresh_from_db()
    parte.refresh_from_db()
    assert solicitud.estado == EstadoSolicitud.PENDIENTE
    assert parte.estado == EstadoParte.LIBRE


@pytest.mark.parametrize("nombre", ["aceptar_solicitud", "rechazar_solicitud"])
def test_decidir_dos_veces_se_explica_y_no_cambia_nada(nombre: str) -> None:
    problema, parte = publicado()
    solicitud = crear_solicitud(parte, crear_tesista(), estado=EstadoSolicitud.RECHAZADA.value)
    respuesta = entrar(problema.asignado).post(reverse(nombre, args=[solicitud.pk]), follow=True)
    assert respuesta.status_code == 200
    assert any("ya está rechazada" in texto for texto in mensajes(respuesta))
    solicitud.refresh_from_db()
    assert solicitud.estado == EstadoSolicitud.RECHAZADA


def test_decidir_una_solicitud_que_no_existe_es_404() -> None:
    respuesta = entrar(crear_admin()).post(reverse("aceptar_solicitud", args=[9999]))
    assert respuesta.status_code == 404


# --- una parte con solicitudes no se borra desde la revisión ---


def test_borrar_una_parte_libre_con_solicitudes_se_explica_y_no_es_un_500() -> None:
    problema, parte = publicado()
    crear_solicitud(parte, crear_tesista())
    datos = {
        "titulo": problema.titulo,
        "descripcion": problema.descripcion,
        "justificacion": problema.justificacion,
        "palabras_clave": problema.palabras_clave,
        "entidad_beneficiaria": problema.entidad_beneficiaria,
        "proyecto": "",
        "tematicas": [crear_tematica().pk],
        **datos_partes(
            {"id": parte.pk, "problema": problema.pk, "titulo": parte.titulo, "DELETE": "on"},
            iniciales=1,
        ),
    }
    respuesta = entrar(problema.asignado).post(reverse("revisar", args=[problema.pk]), datos)
    assert respuesta.status_code == 200
    assert ERROR_BORRAR_CON_SOLICITUDES.format(titulo=parte.titulo) in respuesta.content.decode()
    assert problema.partes.count() == 1
    assert Solicitud.objects.count() == 1


def test_la_revision_solo_ofrece_borrar_las_partes_que_se_pueden_borrar() -> None:
    problema, _ = publicado()
    pedida = crear_parte(problema, titulo="Pedida")
    crear_solicitud(pedida, crear_tesista())
    crear_parte(problema, titulo="Ocupada", estado=EstadoParte.EN_DESARROLLO.value)
    contenido = entrar(problema.asignado).get(reverse("revisar", args=[problema.pk])).content
    pagina = contenido.decode()
    assert 'name="partes-0-DELETE"' in pagina
    assert 'name="partes-1-DELETE"' not in pagina
    assert 'name="partes-2-DELETE"' not in pagina
    assert ERROR_BORRAR_CON_SOLICITUDES.format(titulo="Pedida") in pagina
    assert "«Ocupada» está en desarrollo" in pagina


# --- lo público y lo propio ---


def test_el_detalle_publico_muestra_la_tesis_aceptada_sin_tutor_ni_correos() -> None:
    problema, parte = publicado()
    tesista = crear_tesista(CORREO_TESISTA, first_name="Tania")
    crear_solicitud(
        parte,
        tesista,
        titulo_tesis="Tesis aceptada",
        tutor=TUTOR,
        segundo_nombre="Carlos",
        estado=EstadoSolicitud.ACEPTADA.value,
    )
    crear_solicitud(parte, crear_tesista("otro@ejemplo.cu"), titulo_tesis="Tesis pedida")
    Parte.objects.filter(pk=parte.pk).update(estado=EstadoParte.EN_DESARROLLO.value)
    contenido = Client().get(reverse("detalle", args=[problema.pk])).content.decode()
    assert "Tesis aceptada" in contenido
    assert "Tania y Carlos" in contenido
    assert "Tesis pedida" not in contenido
    assert TUTOR not in contenido
    assert CORREO_TESISTA not in contenido
    assert CORREO_AUTOR not in contenido
    assert "Solicitar esta parte" not in contenido


def test_el_detalle_publico_ofrece_solicitar_solo_las_partes_libres() -> None:
    problema, parte = publicado()
    contenido = Client().get(reverse("detalle", args=[problema.pk])).content.decode()
    assert url_solicitar(parte) in contenido


def test_mis_propuestas_muestra_mis_solicitudes_y_no_las_ajenas_ni_correos() -> None:
    _, parte = publicado()
    tesista = crear_tesista(CORREO_TESISTA)
    crear_solicitud(parte, tesista, titulo_tesis="Mi tesis pedida", tutor=TUTOR)
    crear_solicitud(parte, crear_tesista(CORREO_OTRO), titulo_tesis="Tesis de otra persona")
    contenido = entrar(tesista).get(reverse("mis_propuestas")).content.decode()
    assert "Mis solicitudes de tesis" in contenido
    assert "Mi tesis pedida" in contenido
    assert "Tesis de otra persona" not in contenido
    # El correo propio sale en el menú de la cuenta; los ajenos, nunca.
    assert CORREO_OTRO not in contenido
    assert CORREO_AUTOR not in contenido


def test_mis_propuestas_sin_solicitudes_no_muestra_la_seccion() -> None:
    contenido = entrar(crear_tesista()).get(reverse("mis_propuestas")).content.decode()
    assert "Mis solicitudes de tesis" not in contenido


def test_mis_solicitudes_se_paginan_con_su_propio_parametro() -> None:
    _, parte = publicado()
    tesista = crear_tesista()
    for numero in range(21):
        crear_solicitud(
            parte,
            tesista,
            titulo_tesis=f"Tesis número {numero:02d}",
            estado=EstadoSolicitud.RECHAZADA.value,
        )
    # Más recientes primero: la 20 abre la lista y la 00, la más antigua, queda en la segunda.
    primera = entrar(tesista).get(reverse("mis_propuestas")).content.decode()
    segunda = entrar(tesista).get(reverse("mis_propuestas"), {"solicitudes": 2}).content.decode()
    assert "Tesis número 20" in primera
    assert "Tesis número 00" not in primera
    assert "Tesis número 00" in segunda
    assert "solicitudes=2" in primera


# --- bandeja y campana ---


def test_la_bandeja_de_solicitudes_lista_lo_pendiente_y_enlaza_a_sus_solicitudes() -> None:
    problema, parte = publicado()
    crear_solicitud(parte, crear_tesista())
    crear_solicitud(parte, crear_tesista("otra@ejemplo.cu"))
    respuesta = entrar(problema.asignado).get(reverse("cola_revision"), {"bandeja": "solicitudes"})
    contenido = respuesta.content.decode()
    assert respuesta.status_code == 200
    assert problema.titulo in contenido
    assert url_solicitudes(problema) in contenido
    assert [fila.por_decidir for fila in respuesta.context["pagina"]] == [2]


def test_la_bandeja_de_solicitudes_no_muestra_lo_decidido_ni_lo_ajeno() -> None:
    problema, parte = publicado()
    crear_solicitud(parte, crear_tesista(), estado=EstadoSolicitud.RECHAZADA.value)
    ajeno = asignado_en_estado(
        crear_autor("otro-autor@ejemplo.cu"),
        "disponible",
        institucion=crear_institucion("Otra universidad"),
    )
    crear_solicitud(ajeno.partes.get(), crear_tesista("otra@ejemplo.cu"))
    respuesta = entrar(problema.asignado).get(reverse("cola_revision"), {"bandeja": "solicitudes"})
    assert list(respuesta.context["pagina"]) == []


def test_la_campana_cuenta_las_solicitudes_por_decidir_de_quien_las_decide() -> None:
    problema, parte = publicado()
    crear_solicitud(parte, crear_tesista())
    contenido = entrar(problema.asignado).get(reverse("catalogo")).content.decode()
    assert "Solicitudes de tesis por decidir: 1" in contenido
    otro = crear_investigador(crear_institucion("Otra universidad"))
    assert (
        "Solicitudes de tesis por decidir"
        not in entrar(otro).get(reverse("catalogo")).content.decode()
    )
