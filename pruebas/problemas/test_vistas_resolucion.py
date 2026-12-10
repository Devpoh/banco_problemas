"""Liberar y resolver una parte en pantalla: rol × URL, POST, constancia y lo que ve cada quien."""

from typing import Any

import pytest
from django.test import Client
from django.urls import reverse

from banco.cuentas.models import Usuario
from banco.cuentas.roles import Rol
from banco.problemas.flujo import EstadoSolicitud
from banco.problemas.models import Parte, Problema, Solicitud
from banco.problemas.vistas_solicitudes import MENSAJE_LIBERADA, MENSAJE_RESUELTA
from pruebas.problemas.ayudas import (
    asignado_en_estado,
    crear_admin,
    crear_autor,
    crear_institucion,
    crear_investigador,
    crear_parte,
    crear_solicitud,
    crear_tesista,
)

pytestmark = pytest.mark.django_db
CORREO_AUTOR = "autora-privada@ejemplo.cu"
CORREO_TESISTA = "tesista-privado@ejemplo.cu"
REFERENCIA = "https://repositorio.ejemplo.cu/tesis/42"
DATOS_RESOLVER = {"anio": "2025", "referencia": REFERENCIA}
DATOS_LIBERAR = {"confirmar": "on"}
ACCIONES = [("liberar_parte", DATOS_LIBERAR), ("resolver_parte", DATOS_RESOLVER)]


def entrar(usuario: Usuario | None) -> Client:
    cliente = Client()
    if usuario is not None:
        cliente.force_login(usuario, backend="django.contrib.auth.backends.ModelBackend")
    return cliente


def en_curso() -> tuple[Problema, Parte, Solicitud]:
    """Un publicado y asignado cuya única parte tiene una tesis aceptada."""
    problema = asignado_en_estado(crear_autor(CORREO_AUTOR), "en_desarrollo")
    Parte.objects.filter(problema=problema).update(estado="en_desarrollo")
    parte = problema.partes.get()
    solicitud = crear_solicitud(
        parte,
        crear_tesista(CORREO_TESISTA, first_name="Tania"),
        titulo_tesis="Tesis en curso",
        estado=EstadoSolicitud.ACEPTADA.value,
    )
    return problema, parte, solicitud


def heredada(estado: str) -> tuple[Problema, Parte]:
    """Como la dejó la migración del nivel: sin solicitud ni constancia."""
    estado_problema = "resuelto" if estado == "resuelta" else estado
    problema = asignado_en_estado(crear_autor(CORREO_AUTOR), estado_problema)
    Parte.objects.filter(problema=problema).update(estado=estado)
    return problema, problema.partes.get()


def url(nombre: str, parte: Parte) -> str:
    return reverse(nombre, args=[parte.pk])


def pantalla(problema: Problema, usuario: Usuario | None = None) -> str:
    quien = usuario or problema.asignado
    respuesta = entrar(quien).get(reverse("solicitudes_problema", args=[problema.pk]))
    assert respuesta.status_code == 200
    return str(respuesta.content.decode())


def mensajes(respuesta: Any) -> list[str]:
    return [str(mensaje) for mensaje in respuesta.context["messages"]]


def intacta(parte: Parte, solicitud: Solicitud) -> None:
    parte.refresh_from_db()
    solicitud.refresh_from_db()
    assert (parte.estado, parte.anio_resuelta, parte.referencia) == ("en_desarrollo", None, "")
    assert solicitud.estado == EstadoSolicitud.ACEPTADA


# --- quién puede ---


@pytest.mark.parametrize(("nombre", "datos"), ACCIONES)
def test_anonimo_va_a_entrar_y_no_cambia_nada(nombre: str, datos: dict[str, str]) -> None:
    _, parte, solicitud = en_curso()
    respuesta = Client().post(url(nombre, parte), datos)
    assert respuesta.status_code == 302
    assert respuesta["Location"].startswith("/cuentas/login/")
    intacta(parte, solicitud)


@pytest.mark.parametrize(("nombre", "datos"), ACCIONES)
@pytest.mark.parametrize(
    "quien",
    [
        lambda p: crear_tesista("ajeno@ejemplo.cu"),
        lambda p: crear_investigador(crear_institucion("Otra universidad")),
        lambda p: crear_autor(
            "sin-asignar@ejemplo.cu", rol=Rol.INVESTIGADOR, institucion=p.institucion
        ),
        lambda p: p.autor,
        lambda p: Usuario.objects.get(email=CORREO_TESISTA),
    ],
    ids=["miembro", "investigador-ajeno", "investigador-sin-asignar", "autor", "tesista"],
)
def test_quien_no_revisa_el_problema_no_libera_ni_resuelve(
    nombre: str, datos: dict[str, str], quien: Any
) -> None:
    problema, parte, solicitud = en_curso()
    respuesta = entrar(quien(problema)).post(url(nombre, parte), datos)
    assert respuesta.status_code == 403
    intacta(parte, solicitud)


@pytest.mark.parametrize(("nombre", "datos"), ACCIONES)
def test_solo_se_admite_post(nombre: str, datos: dict[str, str]) -> None:
    problema, parte, solicitud = en_curso()
    assert entrar(problema.asignado).get(url(nombre, parte), datos).status_code == 405
    intacta(parte, solicitud)


@pytest.mark.parametrize(("nombre", "datos"), ACCIONES)
def test_una_parte_que_no_existe_es_404(nombre: str, datos: dict[str, str]) -> None:
    assert entrar(crear_admin()).post(reverse(nombre, args=[9999]), datos).status_code == 404


@pytest.mark.parametrize(("nombre", "datos"), ACCIONES)
def test_las_partes_de_lo_no_publicado_no_existen(nombre: str, datos: dict[str, str]) -> None:
    problema = asignado_en_estado(crear_autor(), "pendiente")
    parte = crear_parte(problema, estado="en_desarrollo")
    assert entrar(crear_admin()).post(url(nombre, parte), datos).status_code == 404
    parte.refresh_from_db()
    assert parte.estado == "en_desarrollo"


# --- liberar y resolver ---


def test_el_asignado_libera_y_vuelve_a_las_solicitudes() -> None:
    problema, parte, solicitud = en_curso()
    respuesta = entrar(problema.asignado).post(
        url("liberar_parte", parte), DATOS_LIBERAR, follow=True
    )
    assert respuesta.redirect_chain[-1][0] == reverse("solicitudes_problema", args=[problema.pk])
    assert MENSAJE_LIBERADA in mensajes(respuesta)
    parte.refresh_from_db()
    solicitud.refresh_from_db()
    assert (parte.estado, solicitud.estado) == ("libre", "liberada")


def test_liberar_sin_confirmar_se_explica_y_no_cambia_nada() -> None:
    problema, parte, solicitud = en_curso()
    respuesta = entrar(problema.asignado).post(url("liberar_parte", parte), follow=True)
    assert len(mensajes(respuesta)) == 1
    assert MENSAJE_LIBERADA not in mensajes(respuesta)
    intacta(parte, solicitud)


def test_el_admin_resuelve_aunque_no_sea_el_asignado() -> None:
    problema, parte, _ = en_curso()
    respuesta = entrar(crear_admin()).post(
        url("resolver_parte", parte), DATOS_RESOLVER, follow=True
    )
    assert respuesta.redirect_chain[-1][0] == reverse("solicitudes_problema", args=[problema.pk])
    assert MENSAJE_RESUELTA in mensajes(respuesta)
    parte.refresh_from_db()
    assert (parte.estado, parte.anio_resuelta, parte.referencia) == ("resuelta", 2025, REFERENCIA)


@pytest.mark.parametrize(
    ("datos", "trozo"),
    [
        ({"referencia": REFERENCIA}, "Año de la tesis"),
        ({"anio": "dos mil", "referencia": REFERENCIA}, "Año de la tesis"),
        ({"anio": "2999", "referencia": REFERENCIA}, "año de la tesis"),
        ({"anio": "2025", "referencia": "   "}, "Enlace o referencia"),
        ({"anio": "2025", "referencia": "x" * 301}, "Enlace o referencia"),
    ],
)
def test_un_dato_malo_se_explica_en_pantalla_y_no_cambia_nada(
    datos: dict[str, str], trozo: str
) -> None:
    problema, parte, solicitud = en_curso()
    respuesta = entrar(problema.asignado).post(url("resolver_parte", parte), datos, follow=True)
    assert respuesta.status_code == 200
    assert any(trozo in texto for texto in mensajes(respuesta))
    intacta(parte, solicitud)


def test_liberar_una_parte_libre_se_explica_en_pantalla() -> None:
    problema = asignado_en_estado(crear_autor(), "disponible")
    parte = problema.partes.get()
    respuesta = entrar(problema.asignado).post(
        url("liberar_parte", parte), DATOS_LIBERAR, follow=True
    )
    assert any("no está en desarrollo" in texto for texto in mensajes(respuesta))


# --- qué ofrece la pantalla ---


def test_una_parte_en_desarrollo_ofrece_liberar_y_resolver() -> None:
    problema, parte, _ = en_curso()
    contenido = pantalla(problema)
    assert url("liberar_parte", parte) in contenido
    assert url("resolver_parte", parte) in contenido


def test_una_parte_libre_no_ofrece_liberar_ni_resolver() -> None:
    problema = asignado_en_estado(crear_autor(), "disponible")
    parte = problema.partes.get()
    contenido = pantalla(problema)
    assert url("liberar_parte", parte) not in contenido
    assert url("resolver_parte", parte) not in contenido
    assert "Nadie ha solicitado esta parte" in contenido


def test_una_heredada_en_desarrollo_sin_solicitudes_ofrece_las_dos_acciones() -> None:
    problema, parte = heredada("en_desarrollo")
    contenido = pantalla(problema)
    assert url("liberar_parte", parte) in contenido
    assert url("resolver_parte", parte) in contenido
    assert "Tesis sin registrar" in contenido
    assert "Nadie ha solicitado esta parte" not in contenido


def test_una_heredada_resuelta_ofrece_completar_la_constancia_y_no_liberar() -> None:
    problema, parte = heredada("resuelta")
    contenido = pantalla(problema)
    assert "Completar constancia" in contenido
    assert url("resolver_parte", parte) in contenido
    assert url("liberar_parte", parte) not in contenido


def test_con_constancia_se_muestra_y_ya_no_se_ofrece_nada() -> None:
    problema, parte = heredada("resuelta")
    Parte.objects.filter(pk=parte.pk).update(anio_resuelta=2019, referencia=REFERENCIA)
    contenido = pantalla(problema)
    assert "2019" in contenido
    assert f'href="{REFERENCIA}" rel="noopener noreferrer"' in contenido
    assert url("resolver_parte", parte) not in contenido
    assert url("liberar_parte", parte) not in contenido
    assert "Tesis sin registrar" not in contenido


@pytest.mark.parametrize("referencia", ["javascript:alert(1)", "Biblioteca UCI, estante 3"])
def test_una_referencia_que_no_es_web_sale_como_texto(referencia: str) -> None:
    problema, parte = heredada("resuelta")
    Parte.objects.filter(pk=parte.pk).update(anio_resuelta=2019, referencia=referencia)
    contenido = pantalla(problema)
    assert referencia in contenido
    assert f'href="{referencia}"' not in contenido


def test_cada_formulario_tiene_identificadores_propios() -> None:
    problema, parte, _ = en_curso()
    otra = Parte.objects.create(problema=problema, titulo="Otra", estado="en_desarrollo")
    contenido = pantalla(problema)
    for pk in (parte.pk, otra.pk):
        assert contenido.count(f'id="parte-{pk}-anio"') == 1
        assert contenido.count(f'id="parte-{pk}-confirmar"') == 1


# --- la ficha pública ---


def ficha(problema: Problema) -> str:
    respuesta = Client().get(reverse("detalle", args=[problema.pk]))
    assert respuesta.status_code == 200
    return str(respuesta.content.decode())


def con_constancia(referencia: str) -> Problema:
    problema, parte = heredada("resuelta")
    Parte.objects.filter(pk=parte.pk).update(anio_resuelta=2019, referencia=referencia)
    return problema


def test_la_ficha_dice_el_nivel_y_el_estado_de_cada_parte() -> None:
    problema = asignado_en_estado(crear_autor(), "en_desarrollo")
    Parte.objects.filter(problema=problema).update(estado="en_desarrollo", nivel="maestria")
    crear_parte(problema, titulo="La del doctorado", nivel="doctorado")
    crear_parte(problema, titulo="La de pregrado", nivel="pregrado", estado="resuelta")
    trozos = ficha(problema).split('<li class="solicitud">')[1:]
    esperado = [
        ("Maestría", "En desarrollo"),
        ("Doctorado", "Libre"),
        ("Pregrado", "Resuelta"),
    ]
    assert len(trozos) == len(esperado)
    for trozo, (nivel, estado) in zip(trozos, esperado, strict=True):
        propio = trozo.split("</li>")[0]
        assert nivel in propio
        assert estado in propio


def test_la_ficha_conserva_la_tesis_resuelta_y_suma_el_anio_y_el_enlace() -> None:
    problema, parte, _ = en_curso()
    entrar(problema.asignado).post(url("resolver_parte", parte), DATOS_RESOLVER)
    contenido = ficha(problema)
    assert "Tesis en curso" in contenido
    assert "Tania" in contenido
    assert "Tesis defendida en 2025" in contenido
    assert f'href="{REFERENCIA}" rel="noopener noreferrer"' in contenido
    assert CORREO_TESISTA not in contenido


def test_la_ficha_de_una_heredada_con_constancia_no_dice_que_falta_la_tesis() -> None:
    contenido = ficha(con_constancia(REFERENCIA))
    assert "Tesis defendida en 2019" in contenido
    assert "Tesis sin registrar" not in contenido
    assert "Solicitar esta parte" not in contenido


@pytest.mark.parametrize("estado", ["en_desarrollo", "resuelta"])
def test_la_ficha_de_una_heredada_sin_constancia_dice_que_falta_la_tesis(estado: str) -> None:
    problema, _ = heredada(estado)
    contenido = ficha(problema)
    assert "Tesis sin registrar" in contenido
    assert "Tesis defendida" not in contenido


@pytest.mark.parametrize("referencia", ["javascript:alert(1)", "Biblioteca UCI, estante 3"])
def test_la_ficha_no_enlaza_una_referencia_que_no_es_web(referencia: str) -> None:
    contenido = ficha(con_constancia(referencia))
    assert referencia in contenido
    assert f'href="{referencia}"' not in contenido


def test_la_ficha_escapa_la_referencia() -> None:
    contenido = ficha(con_constancia('"><script>alert(1)</script>'))
    assert "<script>alert(1)</script>" not in contenido
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in contenido


# --- lo que ve quien pidió la tesis y el historial ---


def mis_propuestas(solicitud: Solicitud) -> str:
    respuesta = entrar(solicitud.solicitante).get(reverse("mis_propuestas"))
    return str(respuesta.content.decode())


def test_mis_propuestas_explica_que_la_parte_se_libero_y_no_que_esta_pendiente() -> None:
    problema, parte, solicitud = en_curso()
    entrar(problema.asignado).post(url("liberar_parte", parte), DATOS_LIBERAR)
    contenido = mis_propuestas(solicitud)
    assert "Liberada" in contenido
    assert "Se liberó la parte" in contenido
    assert "todavía no la decide" not in contenido
    assert "estado--pendiente" not in contenido


def test_mis_propuestas_dice_que_la_tesis_resolvio_la_parte() -> None:
    problema, parte, solicitud = en_curso()
    entrar(problema.asignado).post(url("resolver_parte", parte), DATOS_RESOLVER)
    contenido = mis_propuestas(solicitud)
    assert "resuelta con tu tesis" in contenido
    assert "la parte es tuya" not in contenido


@pytest.mark.parametrize(("nombre", "datos"), ACCIONES)
def test_el_historial_dice_de_quien_era_la_tesis(nombre: str, datos: dict[str, str]) -> None:
    problema, parte, _ = en_curso()
    entrar(problema.asignado).post(url(nombre, parte), datos)
    respuesta = entrar(crear_admin()).get(reverse("revisar", args=[problema.pk]))
    contenido = " ".join(respuesta.content.decode().split())
    etiqueta = "Parte liberada" if nombre == "liberar_parte" else "Parte resuelta"
    assert f"<strong>{etiqueta}</strong>, tesis de Tania" in contenido
