"""Matriz de permisos: cada rol frente a cada estado, con el usuario anónimo real de Django."""

from types import SimpleNamespace

import pytest
from django.contrib.auth.models import AnonymousUser

from banco.cuentas.roles import Rol
from banco.problemas.flujo import Estado
from banco.problemas.permisos import (
    es_autor,
    falta_nombre,
    puede_asignar,
    puede_corregir,
    puede_entrar_a_revision,
    puede_fusionar_en,
    puede_proponer,
    puede_recibir,
    puede_revisar,
    puede_solicitar,
    puede_ver,
)

ID_AUTOR = 1
ID_OTRO = 2
UCI = 10
OTRA_INSTITUCION = 20
PUBLICOS = ("disponible", "en_desarrollo", "resuelto")
PRIVADOS = ("pendiente", "devuelta", "rechazada", "fusionada")


def persona(
    rol: Rol = Rol.MIEMBRO,
    pk: int = ID_OTRO,
    institucion_id: int = UCI,
    is_active: bool = True,
    first_name: str = "Íñigo",
    last_name: str = "Núñez",
) -> SimpleNamespace:
    return SimpleNamespace(
        is_authenticated=True,
        first_name=first_name,
        last_name=last_name,
        is_active=is_active,
        pk=pk,
        rol=rol,
        institucion_id=institucion_id,
    )


def problema(
    estado: str = "pendiente",
    autor_id: int | None = ID_AUTOR,
    institucion_id: int = UCI,
    asignado_id: int | None = ID_OTRO,
) -> SimpleNamespace:
    """Por defecto, asignado a la persona que devuelve `persona()`."""
    return SimpleNamespace(
        estado=estado,
        autor_id=autor_id,
        institucion_id=institucion_id,
        asignado_id=asignado_id,
    )


@pytest.mark.parametrize("rol", list(Rol))
def test_cualquier_cuenta_con_correo_verificado_propone(rol: Rol) -> None:
    assert puede_proponer(persona(rol), correo_verificado=True) is True


@pytest.mark.parametrize("rol", list(Rol))
def test_sin_correo_verificado_no_propone(rol: Rol) -> None:
    assert puede_proponer(persona(rol), correo_verificado=False) is False


def test_anonimo_no_propone_aunque_se_diga_verificado() -> None:
    assert puede_proponer(AnonymousUser(), correo_verificado=True) is False


@pytest.mark.parametrize(
    ("rol", "entra"), [(Rol.MIEMBRO, False), (Rol.INVESTIGADOR, True), (Rol.ADMIN, True)]
)
def test_solo_investigador_y_admin_entran_a_revision(rol: Rol, entra: bool) -> None:
    assert puede_entrar_a_revision(persona(rol)) is entra


def test_anonimo_no_entra_a_revision() -> None:
    assert puede_entrar_a_revision(AnonymousUser()) is False


def test_sesion_no_autenticada_no_entra_a_revision_aunque_traiga_rol() -> None:
    falso = SimpleNamespace(is_authenticated=False, pk=None, rol=Rol.ADMIN, institucion_id=UCI)
    assert puede_entrar_a_revision(falso) is False


@pytest.mark.parametrize("estado", [*PUBLICOS, *PRIVADOS])
def test_anonimo_no_revisa(estado: str) -> None:
    assert puede_revisar(AnonymousUser(), problema(estado)) is False


def test_sesion_no_autenticada_no_revisa_aunque_traiga_rol_de_admin() -> None:
    falso = SimpleNamespace(is_authenticated=False, pk=None, rol=Rol.ADMIN, institucion_id=UCI)
    assert puede_revisar(falso, problema()) is False


def test_miembro_no_revisa_ni_en_su_institucion() -> None:
    assert puede_revisar(persona(Rol.MIEMBRO), problema()) is False


def test_investigador_revisa_lo_que_tiene_asignado() -> None:
    assert puede_revisar(persona(Rol.INVESTIGADOR), problema()) is True


@pytest.mark.parametrize("asignado_id", [None, ID_AUTOR, 99])
def test_investigador_no_revisa_lo_que_no_le_asignaron(asignado_id: int | None) -> None:
    de_otro = problema(asignado_id=asignado_id)
    assert puede_revisar(persona(Rol.INVESTIGADOR), de_otro) is False
    assert puede_ver(persona(Rol.INVESTIGADOR), de_otro) is False


def test_admin_revisa_sin_que_se_lo_asignen() -> None:
    assert puede_revisar(persona(Rol.ADMIN), problema(asignado_id=None)) is True


def test_investigador_de_otra_institucion_no_revisa() -> None:
    investigador = persona(Rol.INVESTIGADOR, institucion_id=OTRA_INSTITUCION)
    assert puede_revisar(investigador, problema()) is False


def test_admin_revisa_cualquier_institucion() -> None:
    admin = persona(Rol.ADMIN, institucion_id=OTRA_INSTITUCION)
    assert puede_revisar(admin, problema()) is True


@pytest.mark.parametrize("rol", [Rol.INVESTIGADOR, Rol.ADMIN])
def test_investigador_y_admin_revisan_su_propia_propuesta(rol: Rol) -> None:
    assert puede_revisar(persona(rol, pk=ID_AUTOR), problema(asignado_id=ID_AUTOR)) is True


def test_miembro_no_revisa_su_propia_propuesta() -> None:
    assert puede_revisar(persona(Rol.MIEMBRO, pk=ID_AUTOR), problema()) is False


def test_investigador_autor_en_otra_institucion_no_revisa() -> None:
    investigador = persona(Rol.INVESTIGADOR, pk=ID_AUTOR, institucion_id=OTRA_INSTITUCION)
    assert puede_revisar(investigador, problema()) is False


@pytest.mark.parametrize("estado", PUBLICOS)
def test_anonimo_ve_lo_publico(estado: str) -> None:
    assert puede_ver(AnonymousUser(), problema(estado)) is True


@pytest.mark.parametrize("estado", PRIVADOS)
def test_anonimo_no_ve_lo_privado(estado: str) -> None:
    assert puede_ver(AnonymousUser(), problema(estado)) is False


def test_anonimo_no_ve_un_problema_sin_autor() -> None:
    # None == None no debe convertir al anónimo en autor.
    assert puede_ver(AnonymousUser(), problema(autor_id=None)) is False


def test_sesion_no_autenticada_con_el_id_del_autor_no_es_autor() -> None:
    falso = SimpleNamespace(is_authenticated=False, pk=ID_AUTOR, rol=Rol.MIEMBRO, institucion_id=0)
    assert puede_ver(falso, problema("pendiente")) is False
    assert puede_corregir(falso, problema("devuelta")) is False


@pytest.mark.parametrize("estado", PRIVADOS)
def test_autor_ve_su_propuesta_privada(estado: str) -> None:
    assert puede_ver(persona(pk=ID_AUTOR), problema(estado)) is True


@pytest.mark.parametrize("estado", PRIVADOS)
def test_otro_miembro_no_ve_lo_privado(estado: str) -> None:
    assert puede_ver(persona(), problema(estado)) is False


@pytest.mark.parametrize("estado", PRIVADOS)
def test_investigador_de_la_institucion_ve_lo_privado(estado: str) -> None:
    assert puede_ver(persona(Rol.INVESTIGADOR), problema(estado)) is True


@pytest.mark.parametrize("estado", PRIVADOS)
def test_investigador_de_otra_institucion_no_ve_lo_privado(estado: str) -> None:
    investigador = persona(Rol.INVESTIGADOR, institucion_id=OTRA_INSTITUCION)
    assert puede_ver(investigador, problema(estado)) is False


@pytest.mark.parametrize("estado", PRIVADOS)
def test_admin_ve_lo_privado_de_otra_institucion(estado: str) -> None:
    admin = persona(Rol.ADMIN, institucion_id=OTRA_INSTITUCION)
    assert puede_ver(admin, problema(estado)) is True


def test_autor_corrige_su_propuesta_devuelta() -> None:
    assert puede_corregir(persona(pk=ID_AUTOR), problema(Estado.DEVUELTA.value)) is True


@pytest.mark.parametrize("estado", [e.value for e in Estado if e is not Estado.DEVUELTA])
def test_autor_no_corrige_en_otro_estado(estado: str) -> None:
    assert puede_corregir(persona(pk=ID_AUTOR), problema(estado)) is False


@pytest.mark.parametrize("rol", list(Rol))
def test_quien_no_es_autor_no_corrige_aunque_tenga_rol(rol: Rol) -> None:
    assert puede_corregir(persona(rol), problema("devuelta")) is False


def test_anonimo_no_corrige() -> None:
    assert puede_corregir(AnonymousUser(), problema("devuelta", autor_id=None)) is False


@pytest.mark.parametrize(
    ("rol", "puede"), [(Rol.MIEMBRO, False), (Rol.INVESTIGADOR, False), (Rol.ADMIN, True)]
)
def test_solo_el_admin_reparte(rol: Rol, puede: bool) -> None:
    assert puede_asignar(persona(rol)) is puede


def test_sesion_no_autenticada_no_reparte_aunque_traiga_rol_de_admin() -> None:
    falso = SimpleNamespace(is_authenticated=False, pk=None, rol=Rol.ADMIN, institucion_id=UCI)
    assert puede_asignar(falso) is False


@pytest.mark.parametrize(
    ("rol", "institucion_id", "recibe"),
    [
        (Rol.INVESTIGADOR, UCI, True),
        (Rol.INVESTIGADOR, OTRA_INSTITUCION, False),
        (Rol.ADMIN, OTRA_INSTITUCION, True),
        (Rol.MIEMBRO, UCI, False),
    ],
)
def test_quien_puede_recibir_una_asignacion(rol: Rol, institucion_id: int, recibe: bool) -> None:
    assert puede_recibir(persona(rol, institucion_id=institucion_id), problema()) is recibe


@pytest.mark.parametrize("rol", [Rol.INVESTIGADOR, Rol.ADMIN])
def test_una_cuenta_desactivada_no_recibe_asignaciones(rol: Rol) -> None:
    assert puede_recibir(persona(rol, is_active=False), problema()) is False


def test_es_autor_solo_quien_envio_la_propuesta() -> None:
    assert es_autor(persona(pk=ID_AUTOR), problema()) is True
    assert es_autor(persona(), problema()) is False


@pytest.mark.parametrize("estado", PUBLICOS)
def test_investigador_fusiona_en_lo_publicado_de_su_institucion(estado: str) -> None:
    de_otro = problema(estado, asignado_id=None)
    assert puede_fusionar_en(persona(Rol.INVESTIGADOR), de_otro) is True


@pytest.mark.parametrize("estado", PRIVADOS)
def test_investigador_no_fusiona_en_lo_privado_que_no_tiene(estado: str) -> None:
    de_otro = problema(estado, asignado_id=None)
    assert puede_fusionar_en(persona(Rol.INVESTIGADOR), de_otro) is False


def test_investigador_fusiona_en_otra_pendiente_suya() -> None:
    assert puede_fusionar_en(persona(Rol.INVESTIGADOR), problema()) is True


def test_investigador_no_fusiona_en_lo_publicado_de_otra_institucion() -> None:
    ajeno = persona(Rol.INVESTIGADOR, institucion_id=OTRA_INSTITUCION)
    assert puede_fusionar_en(ajeno, problema("disponible", asignado_id=None)) is False


def test_miembro_no_fusiona_en_lo_publicado_de_su_institucion() -> None:
    assert puede_fusionar_en(persona(Rol.MIEMBRO), problema("disponible")) is False


def test_sesion_no_autenticada_no_fusiona_aunque_traiga_rol() -> None:
    falso = SimpleNamespace(
        is_authenticated=False, pk=ID_OTRO, rol=Rol.INVESTIGADOR, institucion_id=UCI
    )
    assert puede_fusionar_en(falso, problema("disponible")) is False


@pytest.mark.parametrize("rol", list(Rol))
def test_cualquier_rol_con_correo_verificado_solicita_una_parte(rol: Rol) -> None:
    assert puede_solicitar(persona(rol), correo_verificado=True) is True


@pytest.mark.parametrize("rol", list(Rol))
def test_sin_correo_verificado_no_solicita(rol: Rol) -> None:
    assert puede_solicitar(persona(rol), correo_verificado=False) is False


def test_anonimo_no_solicita_aunque_se_diga_verificado() -> None:
    assert puede_solicitar(AnonymousUser(), correo_verificado=True) is False


SIN_NOMBRE_COMPLETO = [("", ""), ("Íñigo", ""), ("", "Núñez"), ("   ", "Núñez"), ("Ana", "  ")]


@pytest.mark.parametrize(("nombre", "apellidos"), SIN_NOMBRE_COMPLETO)
def test_sin_nombre_y_apellidos_no_se_propone_ni_se_solicita(nombre: str, apellidos: str) -> None:
    cuenta = persona(first_name=nombre, last_name=apellidos)
    assert falta_nombre(cuenta) is True
    assert puede_proponer(cuenta, correo_verificado=True) is False
    assert puede_solicitar(cuenta, correo_verificado=True) is False


def test_con_nombre_y_apellidos_no_falta_nada() -> None:
    assert falta_nombre(persona()) is False
