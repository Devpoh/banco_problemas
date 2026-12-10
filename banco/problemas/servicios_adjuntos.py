"""Documentos que quien revisa añade o quita, dentro de la edición del problema."""

from collections.abc import Sequence

from banco.cuentas.models import Usuario
from banco.problemas.models import MAX_NOMBRE, Evento, Problema
from banco.problemas.servicios import (
    Archivo,
    borrar_adjuntos,
    guardar_archivos,
    registrar,
    validar_archivos,
)


def aplicar_documentos(
    problema: Problema,
    revisor: Usuario,
    archivos: Sequence[Archivo],
    quitar_ids: Sequence[int],
) -> None:
    """Con el problema bloqueado y como último paso: un fallo posterior dejaría archivos sueltos."""
    # Solo los de este problema: un id ajeno no borra nada.
    a_quitar = list(problema.adjuntos.filter(pk__in=quitar_ids))
    validar_archivos(archivos, existentes=problema.adjuntos.count() - len(a_quitar))
    pasos = [(Evento.Tipo.ADJUNTO_QUITADO, adjunto.nombre_original) for adjunto in a_quitar]
    pasos += [(Evento.Tipo.ADJUNTO_SUBIDO, archivo.name or "") for archivo in archivos]
    borrar_adjuntos(a_quitar)
    guardar_archivos(problema, archivos, de_revision=True)
    for tipo, nombre in pasos:
        registrar(problema, tipo, revisor, detalle=nombre[:MAX_NOMBRE])
