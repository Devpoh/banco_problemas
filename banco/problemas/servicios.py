"""Cambios de datos de los problemas. Un cambio de estado pasa siempre por aquí."""

from collections.abc import Mapping, Sequence
from functools import partial
from typing import Any

from allauth.account.models import EmailAddress
from django.core.exceptions import PermissionDenied
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from django.http import Http404

from banco.cuentas.models import Usuario
from banco.problemas import correos
from banco.problemas.flujo import Estado, validar_transicion
from banco.problemas.models import MAX_NOMBRE_ARCHIVO, Adjunto, Evento, Problema
from banco.problemas.permisos import falta_nombre, puede_corregir, puede_recibir
from banco.problemas.servicios_partes import FilaParte, aplicar
from banco.problemas.validadores import (
    validar_cambio_institucion,
    validar_cantidad,
    validar_contenido,
    validar_proyecto,
    validar_tamano,
)

# Lo único que el autor decide; el estado, el autor y la clasificación no vienen del cliente.
CAMPOS_PROPUESTA = (
    "titulo",
    "descripcion",
    "justificacion",
    "palabras_clave",
    "entidad_beneficiaria",
    "institucion",
    "proyecto",
    "anonimo",
)


# Perezoso: `UploadedFile` solo es genérico para mypy, no en tiempo de ejecución.
type Archivo = UploadedFile[Any]


def registrar(
    problema: Problema,
    tipo: Evento.Tipo,
    actor: Usuario,
    *,
    destinatario: Usuario | None = None,
    detalle: str = "",
) -> None:
    """Anota un paso en el historial, dentro de la transacción de quien lo llama."""
    Evento.objects.create(
        problema=problema, tipo=tipo, actor=actor, destinatario=destinatario, detalle=detalle
    )


def correo_verificado(usuario: Usuario) -> bool:
    return bool(
        EmailAddress.objects.filter(
            user=usuario, email__iexact=usuario.email, verified=True
        ).exists()
    )


def _campos_validos(datos: Mapping[str, Any]) -> dict[str, Any]:
    campos = {nombre: datos[nombre] for nombre in CAMPOS_PROPUESTA}
    proyecto = campos["proyecto"]
    validar_proyecto(campos["institucion"].pk, proyecto.institucion_id if proyecto else None)
    return campos


def validar_archivos(archivos: Sequence[Archivo], existentes: int) -> None:
    """Todo se comprueba antes de guardar nada: un archivo malo no deja medio problema."""
    validar_cantidad(existentes, len(archivos))
    for archivo in archivos:
        validar_tamano(archivo.size or 0)
        validar_contenido(archivo.name or "", archivo.read())
        archivo.seek(0)


def guardar_archivos(
    problema: Problema, archivos: Sequence[Archivo], *, de_revision: bool = False
) -> None:
    for archivo in archivos:
        Adjunto.objects.create(
            problema=problema,
            archivo=archivo,
            nombre_original=(archivo.name or "")[:MAX_NOMBRE_ARCHIVO],
            de_revision=de_revision,
        )


def borrar_adjuntos(adjuntos: Sequence[Adjunto]) -> None:
    for adjunto in adjuntos:
        # El archivo se borra del disco solo si la transacción se confirma.
        transaction.on_commit(partial(adjunto.archivo.storage.delete, str(adjunto.archivo.name)))
        adjunto.delete()


def _avisar(problema_id: int, url_seguimiento: str, *, corregida: bool) -> None:
    transaction.on_commit(
        lambda: correos.avisar_propuesta_recibida(problema_id, url_seguimiento, corregida=corregida)
    )


@transaction.atomic
def proponer(
    autor: Usuario,
    datos: Mapping[str, Any],
    archivos: Sequence[Archivo],
    url_seguimiento: str,
    partes: Sequence[FilaParte] = (),
) -> Problema:
    """Crea una propuesta pendiente con sus partes sugeridas. `DatoInvalido` si algo falla."""
    if falta_nombre(autor):
        raise PermissionDenied
    campos = _campos_validos(datos)
    validar_archivos(archivos, existentes=0)
    problema = Problema.objects.create(autor=autor, **campos)
    guardar_archivos(problema, archivos)
    aplicar(problema, partes)
    _avisar(problema.pk, url_seguimiento, corregida=False)
    return problema


@transaction.atomic
def corregir(
    problema_id: int,
    usuario: Usuario,
    datos: Mapping[str, Any],
    archivos: Sequence[Archivo],
    quitar_ids: Sequence[int],
    url_seguimiento: str,
) -> Problema:
    """El autor corrige una propuesta devuelta y la reenvía a revisión."""
    # Se vuelve a comprobar con la fila bloqueada: el estado pudo cambiar tras abrir el formulario.
    problema = Problema.objects.select_for_update().filter(pk=problema_id).first()
    if problema is None:
        raise Http404
    if not puede_corregir(usuario, problema) or falta_nombre(usuario):
        raise PermissionDenied
    validar_transicion(problema.estado, Estado.PENDIENTE)
    campos = _campos_validos(datos)
    validar_cambio_institucion(
        problema.institucion_id,
        campos["institucion"].pk,
        tiene_unidas=problema.fusionados.exists(),
    )
    # Solo los suyos y de este problema: un id ajeno o de quien revisa no borra nada.
    a_quitar = list(problema.adjuntos.filter(pk__in=quitar_ids, de_revision=False))
    validar_archivos(archivos, existentes=problema.adjuntos.count() - len(a_quitar))
    for nombre, valor in campos.items():
        setattr(problema, nombre, valor)
    problema.estado = Estado.PENDIENTE.value
    problema.motivo = ""
    # Vuelve a quien la tenía, salvo que con el cambio de institución ya no le corresponda.
    pierde_asignacion = problema.asignado is not None and not puede_recibir(
        problema.asignado, problema
    )
    if pierde_asignacion:
        problema.asignado = None
    problema.save()
    registrar(problema, Evento.Tipo.CORREGIDA, usuario)
    if pierde_asignacion:
        registrar(problema, Evento.Tipo.SIN_ASIGNAR, usuario)
    borrar_adjuntos(a_quitar)
    guardar_archivos(problema, archivos)
    _avisar(problema.pk, url_seguimiento, corregida=True)
    return problema
