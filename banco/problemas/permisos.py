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


def _es_autor(usuario: Persona, problema: DatosProblema) -> bool:
    return bool(usuario.is_authenticated and usuario.pk == problema.autor_id)


def puede_proponer(usuario: Persona, correo_verificado: bool) -> bool:
    return bool(usuario.is_authenticated and correo_verificado)


def puede_entrar_a_revision(usuario: Persona) -> bool:
    return bool(usuario.is_authenticated and usuario.rol in ROLES_REVISORES)


def puede_revisar(usuario: Persona, problema: DatosProblema) -> bool:
    """Un admin revisa todo; un investigador, lo de su institución. Ambos, también lo propio."""
    if not usuario.is_authenticated:
        return False
    if usuario.rol == Rol.ADMIN:
        return True
    return bool(
        usuario.rol == Rol.INVESTIGADOR and usuario.institucion_id == problema.institucion_id
    )


def puede_ver(usuario: Persona, problema: DatosProblema) -> bool:
    """Vale para el problema y sus adjuntos."""
    if problema.estado in ESTADOS_PUBLICOS:
        return True
    return _es_autor(usuario, problema) or puede_revisar(usuario, problema)


def puede_corregir(usuario: Persona, problema: DatosProblema) -> bool:
    return problema.estado == Estado.DEVUELTA and _es_autor(usuario, problema)
