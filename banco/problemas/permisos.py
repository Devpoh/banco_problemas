"""Quién puede qué. Puro: recibe datos ya cargados y no consulta nada."""

from typing import Any, Protocol

from banco.cuentas.roles import ROLES_REVISORES, Rol
from banco.problemas.flujo import ESTADOS_PUBLICOS, Estado

# `Usuario` o `AnonymousUser`; no se importa el modelo para seguir sin ORM.
Persona = Any


class DatosProblema(Protocol):
    @property
    def autor_id(self) -> int | None: ...
    @property
    def institucion_id(self) -> int | None: ...
    @property
    def estado(self) -> str: ...
    @property
    def asignado_id(self) -> int | None: ...


def es_autor(usuario: Persona, problema: DatosProblema) -> bool:
    return bool(usuario.is_authenticated and usuario.pk == problema.autor_id)


def _es_investigador_de(usuario: Persona, problema: DatosProblema) -> bool:
    return bool(
        usuario.rol == Rol.INVESTIGADOR and usuario.institucion_id == problema.institucion_id
    )


def falta_nombre(usuario: Persona) -> bool:
    """Lo que propone o desarrolla sale con su nombre; sin él saldría «Usuario sin nombre»."""
    return not (usuario.first_name.strip() and usuario.last_name.strip())


def puede_proponer(usuario: Persona, correo_verificado: bool) -> bool:
    return bool(usuario.is_authenticated and correo_verificado and not falta_nombre(usuario))


def puede_entrar_a_revision(usuario: Persona) -> bool:
    return bool(usuario.is_authenticated and usuario.rol in ROLES_REVISORES)


def puede_solicitar(usuario: Persona, correo_verificado: bool) -> bool:
    """Quién pide una parte como tema de tesis; el estado de la parte lo valida `flujo`."""
    return bool(usuario.is_authenticated and correo_verificado and not falta_nombre(usuario))


def puede_asignar(usuario: Persona) -> bool:
    return bool(usuario.is_authenticated and usuario.rol == Rol.ADMIN)


def puede_recibir(destinatario: Persona, problema: DatosProblema) -> bool:
    """A quién se le puede asignar: un admin o un investigador de la institución, activos."""
    if not destinatario.is_active:
        return False
    return bool(destinatario.rol == Rol.ADMIN or _es_investigador_de(destinatario, problema))


def puede_revisar(usuario: Persona, problema: DatosProblema) -> bool:
    """Un admin revisa todo; un investigador, solo lo que le asignaron en su institución."""
    if not usuario.is_authenticated:
        return False
    if usuario.rol == Rol.ADMIN:
        return True
    return _es_investigador_de(usuario, problema) and usuario.pk == problema.asignado_id


def puede_fusionar_en(usuario: Persona, principal: DatosProblema) -> bool:
    """Además de lo suyo, un investigador puede unir a algo ya publicado de su institución."""
    if puede_revisar(usuario, principal):
        return True
    return bool(
        usuario.is_authenticated
        and principal.estado in ESTADOS_PUBLICOS
        and _es_investigador_de(usuario, principal)
    )


def puede_ver(usuario: Persona, problema: DatosProblema) -> bool:
    """Vale para el problema y sus adjuntos."""
    if problema.estado in ESTADOS_PUBLICOS:
        return True
    return es_autor(usuario, problema) or puede_revisar(usuario, problema)


def puede_corregir(usuario: Persona, problema: DatosProblema) -> bool:
    return problema.estado == Estado.DEVUELTA and es_autor(usuario, problema)
