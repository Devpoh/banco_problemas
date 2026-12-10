"""Avisos a los autores: texto, destinatarios, privacidad entre autores y fallos de envío."""

import logging
from smtplib import SMTPServerDisconnected
from typing import Any

import pytest
from django.core import mail

from banco.problemas import correos
from banco.problemas.flujo import Estado
from banco.problemas.models import Problema, Solicitud
from pruebas.problemas.ayudas import (
    crear_autor,
    crear_problema,
    crear_solicitud,
    crear_tesista,
    en_estado,
)

pytestmark = pytest.mark.django_db
URL = "https://banco.ejemplo.cu/problemas/mis-propuestas/"
ID_INEXISTENTE = 999_999
TITULO_PRINCIPAL = "Título privado de la principal"
MOTIVO_PRINCIPAL = "Motivo privado de la principal"
SITUACIONES = {
    "disponible": ("Tu propuesta está disponible: ", "está disponible en el banco de problemas"),
    "devuelta": ("Tu propuesta necesita cambios: ", "necesita cambios antes de publicarse"),
    "rechazada": ("Tu propuesta no se publicará: ", "no se publicará"),
    "fusionada": ("Tu propuesta se unió a otra: ", "se unió a otra propuesta parecida"),
    "en_desarrollo": ("Tu propuesta está en desarrollo: ", "ya tiene a alguien trabajando"),
    "resuelto": ("Tu propuesta fue resuelta: ", "fue resuelta"),
}


def unir(principal: Problema, correo: str, titulo: str = "Mi propuesta unida") -> Problema:
    return crear_problema(
        crear_autor(correo, first_name="Berta"),
        titulo=titulo,
        estado=Estado.FUSIONADA,
        fusionado_en=principal,
    )


def romper_para(monkeypatch: pytest.MonkeyPatch, correo_roto: str) -> None:
    original = correos.send_mail

    def enviar(asunto: str, cuerpo: str, origen: Any, destino: list[str]) -> int:
        if destino == [correo_roto]:
            raise OSError("sin conexión")
        return original(asunto, cuerpo, origen, destino)

    monkeypatch.setattr(correos, "send_mail", enviar)


# --- propuesta recibida o corregida ---


def test_aviso_de_recibida_saluda_y_enlaza() -> None:
    autor = crear_autor(first_name="Ñico")
    problema = crear_problema(autor)
    correos.avisar_propuesta_recibida(problema.pk, URL, corregida=False)
    correo = mail.outbox[0]
    assert correo.to == [autor.email]
    assert correo.subject == "Recibimos tu propuesta: Detección de años atípicos"
    assert correo.body.startswith("Hola Ñico,\n\nRecibimos tu propuesta «Detección")
    assert URL in correo.body


def test_aviso_de_corregida_usa_su_texto() -> None:
    problema = crear_problema(crear_autor())
    correos.avisar_propuesta_recibida(problema.pk, URL, corregida=True)
    assert mail.outbox[0].subject == "Recibimos tu corrección: Detección de años atípicos"
    assert "Volvió a la cola de revisión" in mail.outbox[0].body


def test_sin_nombre_saluda_sin_espacio_de_mas() -> None:
    problema = crear_problema(crear_autor(first_name="   "))
    correos.avisar_propuesta_recibida(problema.pk, URL, corregida=False)
    assert mail.outbox[0].body.startswith("Hola,\n")


def test_un_titulo_con_saltos_de_linea_queda_en_una_linea() -> None:
    problema = crear_problema(crear_autor(), titulo="Primera\r\nBcc: x@ejemplo.cu")
    correos.avisar_propuesta_recibida(problema.pk, URL, corregida=False)
    assert mail.outbox[0].subject == "Recibimos tu propuesta: Primera Bcc: x@ejemplo.cu"


def test_aviso_de_un_problema_borrado_no_envia_nada() -> None:
    correos.avisar_propuesta_recibida(ID_INEXISTENTE, URL, corregida=False)
    assert mail.outbox == []


def test_un_fallo_al_avisar_la_recepcion_se_registra(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    autor = crear_autor()
    problema = crear_problema(autor)
    romper_para(monkeypatch, autor.email)
    with caplog.at_level(logging.ERROR):
        correos.avisar_propuesta_recibida(problema.pk, URL, corregida=False)
    assert f"No se pudo enviar el aviso del problema {problema.pk}" in caplog.text


# --- decisiones ---


@pytest.mark.parametrize("estado", sorted(SITUACIONES))
def test_cada_decision_tiene_su_asunto_y_su_texto(estado: str) -> None:
    autor = crear_autor(first_name="Ana")
    problema = en_estado(autor, estado)
    correos.avisar_decision(problema.pk, URL)
    asunto, situacion = SITUACIONES[estado]
    correo = mail.outbox[0]
    assert correo.to == [autor.email]
    assert correo.subject == f"{asunto}Detección de años atípicos"
    assert correo.body.startswith(
        f"Hola Ana,\n\nTu propuesta «Detección de años atípicos» {situacion}"
    )
    assert URL in correo.body


@pytest.mark.parametrize("estado", ["devuelta", "rechazada"])
def test_devuelta_o_rechazada_incluyen_el_motivo(estado: str) -> None:
    problema = en_estado(crear_autor(), estado, motivo="Falta el año")
    correos.avisar_decision(problema.pk, URL)
    assert "\n\nMotivo: Falta el año\n\n" in mail.outbox[0].body


@pytest.mark.parametrize("estado", ["disponible", "fusionada", "en_desarrollo", "resuelto"])
def test_las_demas_decisiones_no_llevan_motivo(estado: str) -> None:
    problema = en_estado(crear_autor(), estado, motivo="Texto antiguo")
    correos.avisar_decision(problema.pk, URL)
    assert "Motivo" not in mail.outbox[0].body


def test_una_pendiente_no_genera_aviso_de_decision() -> None:
    problema = crear_problema(crear_autor())
    correos.avisar_decision(problema.pk, URL)
    assert mail.outbox == []


def test_decision_de_un_problema_borrado_no_envia_nada() -> None:
    correos.avisar_decision(ID_INEXISTENTE, URL)
    assert mail.outbox == []


def test_un_titulo_con_saltos_no_rompe_el_asunto_de_la_decision() -> None:
    problema = en_estado(crear_autor(), "disponible", titulo="Uno\nDos")
    correos.avisar_decision(problema.pk, URL)
    assert mail.outbox[0].subject == "Tu propuesta está disponible: Uno Dos"


# --- autores de propuestas fusionadas ---


@pytest.mark.parametrize(
    ("estado", "etiqueta"),
    [
        ("disponible", "Disponible"),
        ("en_desarrollo", "En desarrollo"),
        ("resuelto", "Resuelto"),
        ("rechazada", "Rechazada"),
    ],
)
def test_los_autores_fusionados_siguen_a_la_principal(estado: str, etiqueta: str) -> None:
    principal = en_estado(crear_autor(), estado)
    unida = unir(principal, "berta@ejemplo.cu")
    correos.avisar_decision(principal.pk, URL)
    assert [correo.to for correo in mail.outbox] == [[principal.autor.email], [unida.autor.email]]
    aviso = mail.outbox[1]
    assert aviso.subject == "Novedades de tu propuesta: Mi propuesta unida"
    assert aviso.body.startswith(
        f"Hola Berta,\n\nLa propuesta a la que se unió tu «Mi propuesta unida» pasó a «{etiqueta}»."
    )
    assert URL in aviso.body


def test_devolver_la_principal_no_avisa_a_los_fusionados() -> None:
    principal = en_estado(crear_autor(), "devuelta")
    unir(principal, "berta@ejemplo.cu")
    correos.avisar_decision(principal.pk, URL)
    assert [correo.to for correo in mail.outbox] == [[principal.autor.email]]


def test_el_aviso_al_fusionado_no_revela_la_principal() -> None:
    principal = en_estado(
        crear_autor("privada@ejemplo.cu"),
        "rechazada",
        titulo=TITULO_PRINCIPAL,
        motivo=MOTIVO_PRINCIPAL,
    )
    unir(principal, "berta@ejemplo.cu")
    correos.avisar_decision(principal.pk, URL)
    aviso = mail.outbox[1]
    texto = f"{aviso.subject} {aviso.body} {aviso.to}"
    assert TITULO_PRINCIPAL not in texto
    assert MOTIVO_PRINCIPAL not in texto
    assert "privada@ejemplo.cu" not in texto


def test_quien_es_autor_de_la_principal_y_de_una_unida_recibe_un_solo_correo() -> None:
    autor = crear_autor()
    principal = en_estado(autor, "disponible")
    crear_problema(autor, estado=Estado.FUSIONADA, fusionado_en=principal)
    correos.avisar_decision(principal.pk, URL)
    assert [correo.to for correo in mail.outbox] == [[autor.email]]


def test_un_autor_con_dos_unidas_recibe_un_solo_correo() -> None:
    principal = en_estado(crear_autor(), "disponible")
    unida = unir(principal, "berta@ejemplo.cu")
    crear_problema(unida.autor, estado=Estado.FUSIONADA, fusionado_en=principal)
    correos.avisar_decision(principal.pk, URL)
    assert [correo.to for correo in mail.outbox] == [[principal.autor.email], [unida.autor.email]]


def test_un_fallo_con_un_autor_no_impide_avisar_a_los_demas(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    principal = en_estado(crear_autor(), "disponible")
    rota = unir(principal, "rota@ejemplo.cu")
    sana = unir(principal, "sana@ejemplo.cu")
    romper_para(monkeypatch, "rota@ejemplo.cu")
    with caplog.at_level(logging.ERROR):
        correos.avisar_decision(principal.pk, URL)
    destinos = [correo.to for correo in mail.outbox]
    assert [principal.autor.email] in destinos
    assert [sana.autor.email] in destinos
    assert f"No se pudo enviar el aviso del problema {rota.pk}" in caplog.text


def colgar_desde(
    monkeypatch: pytest.MonkeyPatch, correo_colgado: str, fallo: type[Exception] = TimeoutError
) -> list[list[str]]:
    """Simula un servidor que deja de responder y anota cada intento."""
    intentos: list[list[str]] = []

    def enviar(_asunto: str, _cuerpo: str, _origen: Any, destino: list[str]) -> int:
        intentos.append(destino)
        if destino == [correo_colgado]:
            raise fallo("el servidor no responde")
        return 1

    monkeypatch.setattr(correos, "send_mail", enviar)
    return intentos


@pytest.mark.parametrize("fallo", [TimeoutError, SMTPServerDisconnected])
def test_si_el_servidor_no_responde_al_primero_no_insiste_con_los_fusionados(
    fallo: type[Exception],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    autor = crear_autor()
    principal = en_estado(autor, "disponible")
    unir(principal, "berta@ejemplo.cu")
    intentos = colgar_desde(monkeypatch, autor.email, fallo)
    with caplog.at_level(logging.ERROR):
        correos.avisar_decision(principal.pk, URL)
    assert intentos == [[autor.email]]
    assert f"No se pudo enviar el aviso del problema {principal.pk}" in caplog.text


@pytest.mark.parametrize("fallo", [TimeoutError, SMTPServerDisconnected])
def test_si_el_servidor_deja_de_responder_a_mitad_no_sigue(
    fallo: type[Exception],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    principal = en_estado(crear_autor(), "disponible")
    colgada = unir(principal, "colgada@ejemplo.cu")
    unir(principal, "siguiente@ejemplo.cu")
    Problema.objects.filter(pk=colgada.pk).update(creado="2020-01-01T00:00:00Z")
    intentos = colgar_desde(monkeypatch, "siguiente@ejemplo.cu", fallo)
    with caplog.at_level(logging.ERROR):
        correos.avisar_decision(principal.pk, URL)
    assert intentos == [[principal.autor.email], ["siguiente@ejemplo.cu"]]


# --- decisión sobre una solicitud de tesis ---


def solicitud_de(estado: str, **campos: Any) -> Solicitud:
    problema = en_estado(crear_autor("autor-privado@ejemplo.cu"), "disponible")
    return crear_solicitud(
        problema.partes.get(), crear_tesista(first_name="Carla"), estado=estado, **campos
    )


def test_aviso_de_solicitud_aceptada_dice_que_la_parte_es_suya() -> None:
    solicitud = solicitud_de("aceptada", titulo_tesis="Modelo\nde alertas")
    correos.avisar_solicitud(solicitud.pk, URL)
    correo = mail.outbox[0]
    assert correo.to == [solicitud.solicitante.email]
    assert correo.subject == f"Aceptaron tu solicitud de tesis: {solicitud.parte.titulo}"
    assert "Hola Carla," in correo.body
    assert "con la tesis «Modelo de alertas», fue aceptada: la parte es tuya." in correo.body
    assert URL in correo.body
    assert "autor-privado@ejemplo.cu" not in correo.body


def test_aviso_de_solicitud_rechazada_dice_que_no_se_acepto() -> None:
    solicitud = solicitud_de("rechazada")
    correos.avisar_solicitud(solicitud.pk, URL)
    assert mail.outbox[0].subject.startswith("No se aceptó tu solicitud de tesis: ")
    assert "«Mi tesis», no se aceptó." in mail.outbox[0].body


def test_una_solicitud_pendiente_no_se_avisa() -> None:
    correos.avisar_solicitud(solicitud_de("pendiente").pk, URL)
    assert mail.outbox == []


def test_avisar_una_solicitud_que_ya_no_existe_no_falla() -> None:
    correos.avisar_solicitud(ID_INEXISTENTE, URL)
    assert mail.outbox == []


def test_un_fallo_de_envio_de_la_solicitud_se_registra_y_no_se_propaga(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    solicitud = solicitud_de("aceptada")
    romper_para(monkeypatch, solicitud.solicitante.email)
    with caplog.at_level(logging.ERROR):
        correos.avisar_solicitud(solicitud.pk, URL)
    assert "No se pudo enviar el aviso del problema" in caplog.text


# --- asignación a quien revisa ---


@pytest.mark.parametrize("que_falta", ["problema", "destinatario"])
def test_avisar_una_asignacion_cuyo_problema_o_destinatario_ya_no_existe_no_falla(
    que_falta: str,
) -> None:
    problema = crear_problema(crear_autor())
    destinatario = crear_autor("revisor@ejemplo.cu")
    problema_id = ID_INEXISTENTE if que_falta == "problema" else problema.pk
    destinatario_id = ID_INEXISTENTE if que_falta == "destinatario" else destinatario.pk
    correos.avisar_asignacion(problema_id, destinatario_id, URL)
    assert mail.outbox == []


def test_avisar_una_asignacion_escribe_a_quien_revisa() -> None:
    problema = crear_problema(crear_autor(), titulo="Radar\ncostero")
    destinatario = crear_autor("revisor@ejemplo.cu", first_name="Rosa")
    correos.avisar_asignacion(problema.pk, destinatario.pk, URL)
    assert [correo.to for correo in mail.outbox] == [[destinatario.email]]
    assert mail.outbox[0].subject == "Tienes una propuesta por revisar: Radar costero"
    assert "Hola Rosa," in mail.outbox[0].body
