"""Estados de un problema y transiciones permitidas. Puro: sin ORM, red, archivos ni reloj."""

from collections.abc import Iterable, Sequence
from datetime import datetime, timedelta
from enum import StrEnum


class Estado(StrEnum):
    PENDIENTE = "pendiente"
    DISPONIBLE = "disponible"
    DEVUELTA = "devuelta"
    RECHAZADA = "rechazada"
    FUSIONADA = "fusionada"
    EN_DESARROLLO = "en_desarrollo"
    RESUELTO = "resuelto"


ETIQUETAS_ESTADO: dict[str, str] = {
    Estado.PENDIENTE.value: "Pendiente",
    Estado.DISPONIBLE.value: "Disponible",
    Estado.DEVUELTA.value: "Devuelta",
    Estado.RECHAZADA.value: "Rechazada",
    Estado.FUSIONADA.value: "Fusionada",
    Estado.EN_DESARROLLO.value: "En desarrollo",
    Estado.RESUELTO.value: "Resuelto",
}


class EstadoParte(StrEnum):
    LIBRE = "libre"
    EN_DESARROLLO = "en_desarrollo"
    RESUELTA = "resuelta"


ETIQUETAS_ESTADO_PARTE: dict[str, str] = {
    EstadoParte.LIBRE.value: "Libre",
    EstadoParte.EN_DESARROLLO.value: "En desarrollo",
    EstadoParte.RESUELTA.value: "Resuelta",
}


class EstadoSolicitud(StrEnum):
    PENDIENTE = "pendiente"
    ACEPTADA = "aceptada"
    RECHAZADA = "rechazada"
    # Aceptada y luego abandonada: la parte volvió a quedar libre y la tesis ya no cuenta.
    LIBERADA = "liberada"


ETIQUETAS_ESTADO_SOLICITUD: dict[str, str] = {
    EstadoSolicitud.PENDIENTE.value: "Pendiente",
    EstadoSolicitud.ACEPTADA.value: "Aceptada",
    EstadoSolicitud.RECHAZADA.value: "Rechazada",
    EstadoSolicitud.LIBERADA.value: "Liberada",
}

SITUACION_PARA_EL_AUTOR: dict[str, str] = {
    Estado.PENDIENTE.value: "En espera de que un investigador la revise.",
    Estado.DISPONIBLE.value: "Publicada. Ya se puede elegir como tema de tesis.",
    Estado.DEVUELTA.value: "Un investigador pidió cambios. Corrígela y vuelve a enviarla.",
    Estado.RECHAZADA.value: "No se publicará.",
    Estado.FUSIONADA.value: "Se unió a otra propuesta parecida. Conservas el crédito como autor.",
    Estado.EN_DESARROLLO.value: "Publicada. Alguien ya trabaja en ella.",
    Estado.RESUELTO.value: "Publicada y resuelta.",
}

ESTADOS_PUBLICOS = frozenset({Estado.DISPONIBLE, Estado.EN_DESARROLLO, Estado.RESUELTO})
ESTADOS_CON_MOTIVO = frozenset({Estado.DEVUELTA, Estado.RECHAZADA})
# Los que un revisor aún puede editar y los únicos que pueden recibir una fusión.
ESTADOS_ABIERTOS = frozenset({Estado.PENDIENTE, *ESTADOS_PUBLICOS})
ORDEN_SEGUIMIENTO = (Estado.DISPONIBLE, Estado.EN_DESARROLLO, Estado.RESUELTO)
# Lo rechazado o fusionado está cerrado: no tiene sentido ponerlo a cargo de nadie.
ESTADOS_ASIGNABLES = frozenset({Estado.PENDIENTE, Estado.DEVUELTA, *ESTADOS_PUBLICOS})
MIN_TEMATICAS_PARA_PUBLICAR = 1
MIN_PARTES_PARA_PUBLICAR = 1
PLAZO_REVISION_DIAS = 15

TRANSICIONES: dict[str, frozenset[Estado]] = {
    Estado.PENDIENTE: frozenset(
        {Estado.DISPONIBLE, Estado.DEVUELTA, Estado.RECHAZADA, Estado.FUSIONADA}
    ),
    Estado.DEVUELTA: frozenset({Estado.PENDIENTE}),
    Estado.DISPONIBLE: frozenset({Estado.EN_DESARROLLO}),
    Estado.EN_DESARROLLO: frozenset({Estado.DISPONIBLE, Estado.RESUELTO}),
    Estado.RESUELTO: frozenset({Estado.EN_DESARROLLO}),
    Estado.RECHAZADA: frozenset(),
    Estado.FUSIONADA: frozenset(),
}

ERROR_TRANSICION = "Un problema «{origen}» no puede pasar a «{destino}»."
ERROR_MOTIVO = "Indica el motivo."
ERROR_PARTES = "Añade al menos una parte antes de publicar."
ERROR_NIVEL = "Indica el nivel de cada parte antes de publicar."
ERROR_TEMATICA = "Indica al menos una temática antes de publicar."
ERROR_APROBAR = "Solo se aprueba una propuesta pendiente."
ERROR_NO_EDITABLE = "Un problema «{estado}» ya no se puede editar."
ERROR_FUSION_MISMA = "Una propuesta no puede fusionarse consigo misma."
ERROR_FUSION_INSTITUCION = "Solo se fusionan propuestas de la misma institución."
ERROR_FUSION_PRINCIPAL = "La propuesta principal debe estar pendiente o publicada."
ERROR_NO_ASIGNABLE = "Un problema «{estado}» ya no se asigna a nadie."
ERROR_BORRAR_PARTE = "Solo se borra una parte libre: «{titulo}» está {estado}."
ERROR_BORRAR_CON_SOLICITUDES = "La parte «{titulo}» tiene solicitudes de tesis y no se borra."
ERROR_SOLICITAR_NO_PUBLICO = "Solo se solicitan partes de un problema publicado."
ERROR_PARTE_OCUPADA = "La parte «{titulo}» ya no está libre: está {estado}."
ERROR_SOLICITUD_DECIDIDA = "Esta solicitud ya está {estado}."
ERROR_NO_EN_DESARROLLO = "La parte «{titulo}» no está en desarrollo: está {estado}."
ERROR_RESOLVER_NO_PUBLICO = "Solo se liberan o resuelven partes de un problema publicado."


class TransicionInvalida(Exception):
    """El cambio de estado no cumple las reglas; su texto se puede mostrar al usuario."""


def puede_transitar(origen: str, destino: str) -> bool:
    return destino in TRANSICIONES.get(origen, frozenset())


def validar_transicion(
    origen: str,
    destino: str,
    *,
    motivo: str = "",
    niveles: Sequence[str] = (),
    num_tematicas: int = 0,
) -> None:
    """Lanza `TransicionInvalida` si el cambio no está permitido o le faltan datos."""
    if not puede_transitar(origen, destino):
        raise TransicionInvalida(
            ERROR_TRANSICION.format(
                origen=ETIQUETAS_ESTADO.get(origen, origen),
                destino=ETIQUETAS_ESTADO.get(destino, destino),
            )
        )
    if destino in ESTADOS_CON_MOTIVO and not motivo.strip():
        raise TransicionInvalida(ERROR_MOTIVO)
    if destino in ESTADOS_PUBLICOS:
        validar_clasificacion(niveles, num_tematicas)


def validar_clasificacion(niveles: Sequence[str], num_tematicas: int) -> None:
    """`niveles` trae el de cada parte: se publica con partes y todas clasificadas."""
    if len(niveles) < MIN_PARTES_PARA_PUBLICAR:
        raise TransicionInvalida(ERROR_PARTES)
    if not all(niveles):
        raise TransicionInvalida(ERROR_NIVEL)
    if num_tematicas < MIN_TEMATICAS_PARA_PUBLICAR:
        raise TransicionInvalida(ERROR_TEMATICA)


def validar_aprobacion(estado: str, niveles: Sequence[str], num_tematicas: int) -> None:
    """Solo se aprueba lo pendiente: el estado de lo publicado lo calculan sus partes."""
    if estado != Estado.PENDIENTE:
        raise TransicionInvalida(ERROR_APROBAR)
    validar_transicion(estado, Estado.DISPONIBLE, niveles=niveles, num_tematicas=num_tematicas)


def validar_edicion(estado: str, niveles: Sequence[str], num_tematicas: int) -> None:
    """Un revisor edita lo abierto; lo ya publicado no puede quedarse sin clasificación."""
    if estado not in ESTADOS_ABIERTOS:
        raise TransicionInvalida(
            ERROR_NO_EDITABLE.format(estado=ETIQUETAS_ESTADO.get(estado, estado))
        )
    if estado in ESTADOS_PUBLICOS:
        validar_clasificacion(niveles, num_tematicas)


def validar_borrado_parte(titulo: str, estado: str, num_solicitudes: int = 0) -> None:
    """Una parte con tesis, en curso o resuelta, o con solicitudes guarda historia: no se borra."""
    if estado != EstadoParte.LIBRE:
        raise TransicionInvalida(
            ERROR_BORRAR_PARTE.format(
                titulo=titulo, estado=ETIQUETAS_ESTADO_PARTE.get(estado, estado).lower()
            )
        )
    if num_solicitudes:
        raise TransicionInvalida(ERROR_BORRAR_CON_SOLICITUDES.format(titulo=titulo))


def validar_solicitud(estado_problema: str, titulo_parte: str, estado_parte: str) -> None:
    """Se solicita una parte libre de un problema publicado."""
    if estado_problema not in ESTADOS_PUBLICOS:
        raise TransicionInvalida(ERROR_SOLICITAR_NO_PUBLICO)
    if estado_parte != EstadoParte.LIBRE:
        raise TransicionInvalida(
            ERROR_PARTE_OCUPADA.format(
                titulo=titulo_parte,
                estado=ETIQUETAS_ESTADO_PARTE.get(estado_parte, estado_parte).lower(),
            )
        )


def validar_decision_solicitud(estado: str) -> None:
    """Solo se decide una solicitud pendiente."""
    if estado != EstadoSolicitud.PENDIENTE:
        raise TransicionInvalida(
            ERROR_SOLICITUD_DECIDIDA.format(
                estado=ETIQUETAS_ESTADO_SOLICITUD.get(estado, estado).lower()
            )
        )


def validar_parte_en_desarrollo(estado_problema: str, titulo_parte: str, estado_parte: str) -> None:
    """Liberar o resolver una parte solo tiene sentido si alguien la desarrolla en lo publicado."""
    if estado_problema not in ESTADOS_PUBLICOS:
        raise TransicionInvalida(ERROR_RESOLVER_NO_PUBLICO)
    if estado_parte != EstadoParte.EN_DESARROLLO:
        raise TransicionInvalida(
            ERROR_NO_EN_DESARROLLO.format(
                titulo=titulo_parte,
                estado=ETIQUETAS_ESTADO_PARTE.get(estado_parte, estado_parte).lower(),
            )
        )


def validar_resolucion(
    estado_problema: str, titulo_parte: str, estado_parte: str, *, tiene_constancia: bool
) -> None:
    """Se resuelve lo que está en desarrollo; una heredada ya resuelta sin registro se completa."""
    heredada = estado_parte == EstadoParte.RESUELTA and not tiene_constancia
    if heredada and estado_problema in ESTADOS_PUBLICOS:
        return
    validar_parte_en_desarrollo(estado_problema, titulo_parte, estado_parte)


def validar_fusion(
    problema_id: int, principal_id: int, estado_principal: str, *, misma_institucion: bool
) -> None:
    """Reglas de la principal; el estado de la que se cierra lo valida `validar_transicion`."""
    if problema_id == principal_id:
        raise TransicionInvalida(ERROR_FUSION_MISMA)
    if not misma_institucion:
        raise TransicionInvalida(ERROR_FUSION_INSTITUCION)
    if estado_principal not in ESTADOS_ABIERTOS:
        raise TransicionInvalida(ERROR_FUSION_PRINCIPAL)


def validar_asignacion(estado: str) -> None:
    if estado not in ESTADOS_ASIGNABLES:
        raise TransicionInvalida(
            ERROR_NO_ASIGNABLE.format(estado=ETIQUETAS_ESTADO.get(estado, estado))
        )


def esta_atrasada(estado: str, desde: datetime, ahora: datetime) -> bool:
    """`desde` es cuando entró a pendiente: incluye lo que tarde en repartirse."""
    return estado == Estado.PENDIENTE and ahora - desde > timedelta(days=PLAZO_REVISION_DIAS)


def estado_por_partes(estados: Iterable[str]) -> Estado | None:
    """Estado de un problema publicado según sus partes; `None` si no tiene ninguna.

    Disponible con todas libres, resuelto con todas resueltas y en desarrollo en otro caso.
    """
    estados = list(estados)
    if not estados:
        return None
    if all(estado == EstadoParte.LIBRE for estado in estados):
        return Estado.DISPONIBLE
    if all(estado == EstadoParte.RESUELTA for estado in estados):
        return Estado.RESUELTO
    return Estado.EN_DESARROLLO
