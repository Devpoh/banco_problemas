"""Usuario, institución y roles."""

from typing import Any, ClassVar

from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models

from banco.cuentas.roles import ETIQUETAS_ROL, ROLES_REVISORES, Rol

NOMBRE_COMUNIDAD_GENERAL = "Comunidad general"
SIGLAS_COMUNIDAD_GENERAL = "CG"
MAX_NOMBRE_INSTITUCION = 200
MAX_SIGLAS_INSTITUCION = 20
MAX_ROL = 20
TEXTO_USUARIO_SIN_NOMBRE = "Usuario sin nombre"


class Institucion(models.Model):
    nombre = models.CharField(max_length=MAX_NOMBRE_INSTITUCION, unique=True)
    siglas = models.CharField(max_length=MAX_SIGLAS_INSTITUCION)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["nombre"]
        verbose_name = "institución"
        verbose_name_plural = "instituciones"

    def __str__(self) -> str:
        return self.nombre


def comunidad_general_id() -> int:
    """Institución de quien no pertenece a ninguna."""
    institucion, _ = Institucion.objects.get_or_create(
        nombre=NOMBRE_COMUNIDAD_GENERAL,
        defaults={"siglas": SIGLAS_COMUNIDAD_GENERAL},
    )
    return institucion.pk


class GestorUsuarios(UserManager["Usuario"]):
    """Crea usuarios identificados por correo, sin nombre de usuario."""

    def _crear(self, email: str, password: str | None, **extra: Any) -> "Usuario":
        if not email:
            raise ValueError("El correo es obligatorio.")
        usuario = self.model(email=self.normalize_email(email), **extra)
        usuario.set_password(password)
        usuario.save(using=self._db)
        return usuario

    def create_user(  # type: ignore[override]
        self, email: str, password: str | None = None, **extra: Any
    ) -> "Usuario":
        return self._crear(email, password, **extra)

    def create_superuser(  # type: ignore[override]
        self, email: str, password: str | None = None, **extra: Any
    ) -> "Usuario":
        extra["rol"] = Rol.ADMIN.value
        return self._crear(email, password, **extra)


class Usuario(AbstractUser):
    username = None  # type: ignore[assignment]
    email = models.EmailField("correo", unique=True)
    rol = models.CharField(max_length=MAX_ROL, choices=ETIQUETAS_ROL, default=Rol.MIEMBRO.value)
    institucion = models.ForeignKey(
        Institucion,
        on_delete=models.PROTECT,
        related_name="usuarios",
        verbose_name="institución",
        blank=True,
        help_text="Si se deja vacía, se usa Comunidad general.",
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    objects: ClassVar[GestorUsuarios] = GestorUsuarios()

    class Meta:
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"

    @property
    def es_revisor(self) -> bool:
        """Para las plantillas; el acceso real lo decide `permisos.py` en cada vista."""
        return self.rol in ROLES_REVISORES

    def clean(self) -> None:
        super().clean()
        self.email = self.email.lower()

    def save(self, *args: Any, **kwargs: Any) -> None:
        # Un correo es la misma cuenta aunque cambien las mayúsculas.
        self.email = self.email.lower()
        # Aquí y no como default del campo: un default consultaría la BD en cada Usuario().
        if self.institucion_id is None:
            self.institucion_id = comunidad_general_id()
        # El rol es la única fuente de verdad del acceso al panel de administración.
        es_admin = self.rol == Rol.ADMIN
        self.is_staff = es_admin
        self.is_superuser = es_admin
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "rol" in update_fields:
            kwargs["update_fields"] = {*update_fields, "is_staff", "is_superuser"}
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        # Nunca el correo: este texto puede acabar en páginas públicas.
        return self.get_full_name() or TEXTO_USUARIO_SIN_NOMBRE
