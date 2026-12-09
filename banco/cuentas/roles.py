"""Roles de usuario. Sin Django, para que `permisos.py` siga siendo puro."""

from enum import StrEnum


class Rol(StrEnum):
    MIEMBRO = "miembro"
    INVESTIGADOR = "investigador"
    ADMIN = "admin"


ROLES_REVISORES = frozenset({Rol.INVESTIGADOR, Rol.ADMIN})

ETIQUETAS_ROL: dict[str, str] = {
    Rol.MIEMBRO.value: "Miembro",
    Rol.INVESTIGADOR.value: "Investigador",
    Rol.ADMIN.value: "Administrador",
}
