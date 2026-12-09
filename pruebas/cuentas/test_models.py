"""Usuario, institución y sincronización del rol con el acceso al panel."""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from banco.cuentas.models import (
    NOMBRE_COMUNIDAD_GENERAL,
    SIGLAS_COMUNIDAD_GENERAL,
    Institucion,
    Usuario,
)
from banco.cuentas.roles import Rol

CLAVE = "Clave-de-prueba-2026"
pytestmark = pytest.mark.django_db


def crear_institucion(nombre: str = "Universidad de Ñames", siglas: str = "UÑ") -> Institucion:
    return Institucion.objects.create(nombre=nombre, siglas=siglas)


def test_crear_usuario_en_memoria_no_consulta_la_base(django_assert_num_queries) -> None:
    with django_assert_num_queries(0):
        Usuario(email="a@ejemplo.cu")


def test_usuario_sin_institucion_queda_en_comunidad_general() -> None:
    usuario = Usuario.objects.create_user("a@ejemplo.cu", CLAVE)
    assert usuario.institucion.nombre == NOMBRE_COMUNIDAD_GENERAL


def test_dos_usuarios_comparten_la_misma_comunidad_general() -> None:
    uno = Usuario.objects.create_user("a@ejemplo.cu", CLAVE)
    dos = Usuario.objects.create_user("b@ejemplo.cu", CLAVE)
    assert uno.institucion_id == dos.institucion_id
    assert Institucion.objects.filter(nombre=NOMBRE_COMUNIDAD_GENERAL).count() == 1


def test_usuario_conserva_la_institucion_indicada() -> None:
    institucion = crear_institucion()
    usuario = Usuario.objects.create_user("a@ejemplo.cu", CLAVE, institucion=institucion)
    assert usuario.institucion == institucion


def test_crear_usuario_sin_correo_falla() -> None:
    with pytest.raises(ValueError, match="correo"):
        Usuario.objects.create_user("", CLAVE)


def test_crear_usuario_normaliza_el_dominio_y_cifra_la_clave() -> None:
    usuario = Usuario.objects.create_user("Ana@EJEMPLO.CU", CLAVE)
    assert usuario.email == "ana@ejemplo.cu"
    assert usuario.password != CLAVE
    assert usuario.check_password(CLAVE)


def test_correo_repetido_falla() -> None:
    Usuario.objects.create_user("a@ejemplo.cu", CLAVE)
    with pytest.raises(IntegrityError), transaction.atomic():
        Usuario.objects.create_user("a@ejemplo.cu", CLAVE)


def test_usuario_nuevo_es_miembro_sin_acceso_al_panel() -> None:
    usuario = Usuario.objects.create_user("a@ejemplo.cu", CLAVE)
    assert usuario.rol == Rol.MIEMBRO
    assert not usuario.is_staff
    assert not usuario.is_superuser


def test_crear_usuario_no_acepta_privilegios_sin_rol_admin() -> None:
    usuario = Usuario.objects.create_user("a@ejemplo.cu", CLAVE, is_staff=True, is_superuser=True)
    assert not usuario.is_staff
    assert not usuario.is_superuser


def test_superusuario_tiene_rol_admin_y_acceso() -> None:
    usuario = Usuario.objects.create_superuser("a@ejemplo.cu", CLAVE)
    assert usuario.rol == Rol.ADMIN
    assert usuario.is_staff
    assert usuario.is_superuser


def test_investigador_no_tiene_acceso_al_panel() -> None:
    usuario = Usuario.objects.create_user("a@ejemplo.cu", CLAVE, rol=Rol.INVESTIGADOR)
    assert not usuario.is_staff
    assert not usuario.is_superuser


def test_quitar_rol_admin_retira_el_acceso() -> None:
    usuario = Usuario.objects.create_superuser("a@ejemplo.cu", CLAVE)
    usuario.rol = Rol.MIEMBRO
    usuario.save()
    usuario.refresh_from_db()
    assert not usuario.is_staff
    assert not usuario.is_superuser


def test_guardar_solo_el_rol_tambien_sincroniza_el_acceso() -> None:
    usuario = Usuario.objects.create_user("a@ejemplo.cu", CLAVE)
    usuario.rol = Rol.ADMIN
    usuario.save(update_fields=["rol"])
    usuario.refresh_from_db()
    assert usuario.is_staff
    assert usuario.is_superuser


def test_no_se_borra_una_institucion_con_usuarios() -> None:
    institucion = crear_institucion()
    Usuario.objects.create_user("a@ejemplo.cu", CLAVE, institucion=institucion)
    with pytest.raises(ProtectedError):
        institucion.delete()


def test_texto_del_usuario_muestra_el_nombre() -> None:
    usuario = Usuario(email="a@ejemplo.cu", first_name="Ñico", last_name="Pérez")
    assert str(usuario) == "Ñico Pérez"


def test_texto_del_usuario_sin_nombre_nunca_expone_el_correo() -> None:
    assert "b@ejemplo.cu" not in str(Usuario(email="b@ejemplo.cu"))


def test_correo_repetido_con_otras_mayusculas_falla() -> None:
    Usuario.objects.create_user("ana@ejemplo.cu", CLAVE)
    with pytest.raises(IntegrityError), transaction.atomic():
        Usuario.objects.create_user("ANA@ejemplo.cu", CLAVE)


def test_validar_detecta_correo_repetido_con_otras_mayusculas() -> None:
    Usuario.objects.create_user("ana@ejemplo.cu", CLAVE)
    with pytest.raises(ValidationError):
        Usuario(email="ANA@ejemplo.cu", password="x").full_clean(exclude=["institucion"])


def test_siglas_de_comunidad_general_ocupadas_no_impiden_crear_usuarios() -> None:
    crear_institucion("Centro de Gestión", SIGLAS_COMUNIDAD_GENERAL)
    usuario = Usuario.objects.create_user("a@ejemplo.cu", CLAVE)
    assert usuario.institucion.nombre == NOMBRE_COMUNIDAD_GENERAL
