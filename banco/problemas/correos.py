"""Avisos por correo a los autores. Un fallo de envío se registra, nunca revierte el cambio."""

import logging
from smtplib import SMTPServerDisconnected

from django.core.mail import send_mail

from banco.cuentas.models import Usuario
from banco.problemas.flujo import (
    ESTADOS_CON_MOTIVO,
    ESTADOS_PUBLICOS,
    ETIQUETAS_ESTADO,
    Estado,
    EstadoSolicitud,
)
from banco.problemas.models import Problema, Solicitud

registro = logging.getLogger(__name__)

ASUNTO_RECIBIDA = "Recibimos tu propuesta: {titulo}"
ASUNTO_CORREGIDA = "Recibimos tu corrección: {titulo}"
CUERPO_RECIBIDA = (
    "Hola{saludo},\n\n"
    "Recibimos tu propuesta «{titulo}». Un investigador la revisará y te avisaremos "
    "por este medio cuando tenga respuesta.\n\n"
    "Puedes seguir su estado aquí:\n{url}\n"
)
CUERPO_CORREGIDA = (
    "Hola{saludo},\n\n"
    "Recibimos la corrección de tu propuesta «{titulo}». Volvió a la cola de revisión "
    "y te avisaremos cuando tenga respuesta.\n\n"
    "Puedes seguir su estado aquí:\n{url}\n"
)
# Estado al que llegó la propuesta: (asunto, lo que le pasó).
AVISOS_DECISION: dict[str, tuple[str, str]] = {
    Estado.DISPONIBLE.value: (
        "Tu propuesta está disponible: {titulo}",
        "está disponible en el banco de problemas",
    ),
    Estado.DEVUELTA.value: (
        "Tu propuesta necesita cambios: {titulo}",
        "necesita cambios antes de publicarse",
    ),
    Estado.RECHAZADA.value: ("Tu propuesta no se publicará: {titulo}", "no se publicará"),
    Estado.FUSIONADA.value: (
        "Tu propuesta se unió a otra: {titulo}",
        "se unió a otra propuesta parecida. Conservas el crédito como autor",
    ),
    Estado.EN_DESARROLLO.value: (
        "Tu propuesta está en desarrollo: {titulo}",
        "ya tiene a alguien trabajando en ella",
    ),
    Estado.RESUELTO.value: ("Tu propuesta fue resuelta: {titulo}", "fue resuelta"),
}
CUERPO_DECISION = (
    "Hola{saludo},\n\n"
    "Tu propuesta «{titulo}» {situacion}.\n\n"
    "{motivo}"
    "Puedes seguir su estado aquí:\n{url}\n"
)
ASUNTO_ASIGNADA = "Tienes una propuesta por revisar: {titulo}"
# No nombra al autor: una propuesta anónima también lo es para quien revisa.
CUERPO_ASIGNADA = (
    "Hola{saludo},\n\n"
    "Te asignaron la propuesta «{titulo}» para que la revises.\n\n"
    "Ábrela aquí:\n{url}\n"
)
ASUNTO_FUSIONADA = "Novedades de tu propuesta: {titulo}"
# No nombra la principal ni su motivo: puede ser una propuesta privada de otra persona.
CUERPO_FUSIONADA = (
    "Hola{saludo},\n\n"
    "La propuesta a la que se unió tu «{titulo}» pasó a «{estado}». "
    "Conservas el crédito como autor.\n\n"
    "Puedes seguir su estado aquí:\n{url}\n"
)
AVISOS_SOLICITUD: dict[str, tuple[str, str]] = {
    EstadoSolicitud.ACEPTADA.value: (
        "Aceptaron tu solicitud de tesis: {parte}",
        "fue aceptada: la parte es tuya",
    ),
    EstadoSolicitud.RECHAZADA.value: (
        "No se aceptó tu solicitud de tesis: {parte}",
        "no se aceptó",
    ),
}
# No nombra a quien decidió ni a los demás solicitantes.
CUERPO_SOLICITUD = (
    "Hola{saludo},\n\n"
    "Tu solicitud de la parte «{parte}» del problema «{titulo}», con la tesis «{tesis}», "
    "{situacion}.\n\n"
    "Puedes verla aquí:\n{url}\n"
)
ESTADOS_AVISO_FUSIONADOS = frozenset({*ESTADOS_PUBLICOS, Estado.RECHAZADA})
# Al conectar salta `TimeoutError`; si calla ya conectado, smtplib lo convierte en el otro.
SIN_RESPUESTA = (TimeoutError, SMTPServerDisconnected)


def _una_linea(texto: str) -> str:
    # Un salto de línea en el asunto sería inyección de cabeceras: Django lo rechaza.
    return " ".join(texto.split())


def _saludo(autor: Usuario) -> str:
    nombre = _una_linea(autor.first_name)
    return f" {nombre}" if nombre else ""


def _enviar(problema_id: int, destinatario: str, asunto: str, cuerpo: str) -> bool:
    """Devuelve False si el servidor no responde: insistir solo alargaría la espera."""
    try:
        send_mail(asunto, cuerpo, None, [destinatario])
    except SIN_RESPUESTA:
        registro.exception("No se pudo enviar el aviso del problema %s", problema_id)
        return False
    except Exception:
        registro.exception("No se pudo enviar el aviso del problema %s", problema_id)
    return True


def avisar_propuesta_recibida(problema_id: int, url_seguimiento: str, *, corregida: bool) -> None:
    problema = Problema.objects.select_related("autor").filter(pk=problema_id).first()
    if problema is None:
        return
    titulo = _una_linea(problema.titulo)
    plantilla_asunto, plantilla_cuerpo = (
        (ASUNTO_CORREGIDA, CUERPO_CORREGIDA) if corregida else (ASUNTO_RECIBIDA, CUERPO_RECIBIDA)
    )
    _enviar(
        problema_id,
        problema.autor.email,
        plantilla_asunto.format(titulo=titulo),
        plantilla_cuerpo.format(saludo=_saludo(problema.autor), titulo=titulo, url=url_seguimiento),
    )


def avisar_asignacion(problema_id: int, destinatario_id: int, url_revision: str) -> None:
    problema = Problema.objects.filter(pk=problema_id).first()
    destinatario = Usuario.objects.filter(pk=destinatario_id).first()
    if problema is None or destinatario is None:
        return
    titulo = _una_linea(problema.titulo)
    _enviar(
        problema_id,
        destinatario.email,
        ASUNTO_ASIGNADA.format(titulo=titulo),
        CUERPO_ASIGNADA.format(saludo=_saludo(destinatario), titulo=titulo, url=url_revision),
    )


def avisar_solicitud(solicitud_id: int, url_solicitudes: str) -> None:
    solicitud = (
        Solicitud.objects.select_related("parte__problema", "solicitante")
        .filter(pk=solicitud_id)
        .first()
    )
    if solicitud is None or solicitud.estado not in AVISOS_SOLICITUD:
        return
    asunto, situacion = AVISOS_SOLICITUD[solicitud.estado]
    parte = _una_linea(solicitud.parte.titulo)
    _enviar(
        solicitud.parte.problema_id,
        solicitud.solicitante.email,
        asunto.format(parte=parte),
        CUERPO_SOLICITUD.format(
            saludo=_saludo(solicitud.solicitante),
            parte=parte,
            titulo=_una_linea(solicitud.parte.problema.titulo),
            tesis=_una_linea(solicitud.titulo_tesis),
            situacion=situacion,
            url=url_solicitudes,
        ),
    )


def _avisar_fusionados(principal: Problema, url_seguimiento: str) -> None:
    """Un correo por persona: nadie ve la dirección de otro autor."""
    avisados = {principal.autor_id}
    for unida in principal.fusionados.select_related("autor"):
        if unida.autor_id in avisados:
            continue
        avisados.add(unida.autor_id)
        titulo = _una_linea(unida.titulo)
        enviado = _enviar(
            unida.pk,
            unida.autor.email,
            ASUNTO_FUSIONADA.format(titulo=titulo),
            CUERPO_FUSIONADA.format(
                saludo=_saludo(unida.autor),
                titulo=titulo,
                estado=ETIQUETAS_ESTADO[principal.estado],
                url=url_seguimiento,
            ),
        )
        if not enviado:
            return


def avisar_decision(problema_id: int, url_seguimiento: str) -> None:
    problema = Problema.objects.select_related("autor").filter(pk=problema_id).first()
    if problema is None or problema.estado not in AVISOS_DECISION:
        return
    asunto, situacion = AVISOS_DECISION[problema.estado]
    titulo = _una_linea(problema.titulo)
    motivo = f"Motivo: {problema.motivo}\n\n" if problema.estado in ESTADOS_CON_MOTIVO else ""
    enviado = _enviar(
        problema_id,
        problema.autor.email,
        asunto.format(titulo=titulo),
        CUERPO_DECISION.format(
            saludo=_saludo(problema.autor),
            titulo=titulo,
            situacion=situacion,
            motivo=motivo,
            url=url_seguimiento,
        ),
    )
    if enviado and problema.estado in ESTADOS_AVISO_FUSIONADOS:
        _avisar_fusionados(problema, url_seguimiento)
