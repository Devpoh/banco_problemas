"""Problemas, su clasificación y sus adjuntos. Los cambios de estado van por `servicios.py`."""

import uuid
from pathlib import PurePosixPath
from typing import ClassVar

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from banco.cuentas.models import Institucion
from banco.problemas.flujo import (
    ESTADOS_CON_MOTIVO,
    ETIQUETAS_ESTADO,
    ETIQUETAS_ESTADO_PARTE,
    ETIQUETAS_ESTADO_SOLICITUD,
    Estado,
    EstadoParte,
    EstadoSolicitud,
)
from banco.problemas.validadores import MAX_REFERENCIA, es_enlace

MAX_NOMBRE = 150
MAX_TITULO = 250
MAX_PALABRAS_CLAVE = 300
MAX_ENTIDAD = 200
MAX_NIVEL = 20
MAX_ESTADO = 20
MAX_NOMBRE_ARCHIVO = 255
CARPETA_ADJUNTOS = "adjuntos"

# Ordenados: un conjunto cambia de orden entre ejecuciones y generaría migraciones falsas.
_VALORES_CON_MOTIVO = sorted(estado.value for estado in ESTADOS_CON_MOTIVO)


class Nivel(models.TextChoices):
    PREGRADO = "pregrado", "Pregrado"
    MAESTRIA = "maestria", "Maestría"
    DOCTORADO = "doctorado", "Doctorado"


class Tematica(models.Model):
    nombre = models.CharField(max_length=MAX_NOMBRE, unique=True)
    slug = models.SlugField(max_length=MAX_NOMBRE, unique=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["nombre"]
        verbose_name = "temática"
        verbose_name_plural = "temáticas"

    def __str__(self) -> str:
        return self.nombre


class Proyecto(models.Model):
    nombre = models.CharField(max_length=MAX_NOMBRE)
    descripcion = models.TextField("descripción", blank=True)
    tematica = models.ForeignKey(
        Tematica, on_delete=models.PROTECT, related_name="proyectos", verbose_name="temática"
    )
    institucion = models.ForeignKey(
        Institucion, on_delete=models.PROTECT, related_name="proyectos", verbose_name="institución"
    )

    class Meta:
        ordering: ClassVar[list[str]] = ["nombre"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["institucion", "nombre"], name="proyecto_nombre_unico_por_institucion"
            ),
        ]

    def __str__(self) -> str:
        return self.nombre


class Problema(models.Model):
    titulo = models.CharField("título", max_length=MAX_TITULO)
    descripcion = models.TextField("descripción")
    justificacion = models.TextField("justificación e impacto")
    palabras_clave = models.CharField(max_length=MAX_PALABRAS_CLAVE)
    entidad_beneficiaria = models.CharField(max_length=MAX_ENTIDAD)
    institucion = models.ForeignKey(
        Institucion, on_delete=models.PROTECT, related_name="problemas", verbose_name="institución"
    )
    tematicas = models.ManyToManyField(
        Tematica,
        through="ProblemaTematica",
        related_name="problemas",
        blank=True,
        verbose_name="temáticas",
    )
    proyecto = models.ForeignKey(
        Proyecto, on_delete=models.PROTECT, related_name="problemas", null=True, blank=True
    )
    # PROTECT: cada autor conserva su crédito; una cuenta con propuestas se desactiva.
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="propuestas",
        editable=False,
    )
    anonimo = models.BooleanField("publicar sin mi nombre", default=False)
    estado = models.CharField(
        max_length=MAX_ESTADO,
        choices=ETIQUETAS_ESTADO,
        default=Estado.PENDIENTE.value,
        editable=False,
    )
    motivo = models.TextField(blank=True)
    fusionado_en = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        related_name="fusionados",
        null=True,
        blank=True,
        editable=False,
    )
    responsable = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="problemas_a_cargo",
        null=True,
        blank=True,
    )
    # Quién debe revisarlo ahora; `responsable` es quien lo aprobó.
    asignado = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="asignados",
        null=True,
        blank=True,
        editable=False,
    )
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-creado", "-id"]
        # La cola y el catálogo filtran por estado y ordenan por antigüedad.
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=["estado", "creado"], name="problema_estado_creado"),
        ]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=Q(estado__in=list(ETIQUETAS_ESTADO)), name="problema_estado_valido"
            ),
            models.CheckConstraint(
                condition=~Q(estado__in=_VALORES_CON_MOTIVO, motivo=""),
                name="problema_devuelto_o_rechazado_con_motivo",
            ),
            models.CheckConstraint(
                condition=Q(estado=Estado.FUSIONADA.value, fusionado_en__isnull=False)
                | (~Q(estado=Estado.FUSIONADA.value) & Q(fusionado_en__isnull=True)),
                name="problema_fusion_coherente",
            ),
            models.CheckConstraint(
                condition=~Q(fusionado_en=F("id")), name="problema_no_fusionado_consigo"
            ),
        ]

    def __str__(self) -> str:
        return self.titulo

    @property
    def niveles(self) -> list[str]:
        """Los niveles de sus partes, sin repetir y en orden; usa lo ya cargado con prefetch."""
        presentes = {parte.nivel for parte in self.partes.all()}
        return [etiqueta for valor, etiqueta in Nivel.choices if valor in presentes]


class Parte(models.Model):
    """Un trozo del problema que se resuelve con una tesis. Aquí vive el nivel."""

    problema = models.ForeignKey(Problema, on_delete=models.CASCADE, related_name="partes")
    titulo = models.CharField("título", max_length=MAX_TITULO)
    descripcion = models.TextField("descripción", blank=True)
    # Vacío mientras es una sugerencia del autor: quien revisa lo exige al publicar.
    nivel = models.CharField(max_length=MAX_NIVEL, choices=Nivel.choices, blank=True)
    estado = models.CharField(
        max_length=MAX_ESTADO,
        choices=ETIQUETAS_ESTADO_PARTE,
        default=EstadoParte.LIBRE.value,
        editable=False,
    )
    # Constancia de la solución: solo una parte resuelta con registro la tiene (las heredadas, no).
    anio_resuelta = models.PositiveSmallIntegerField("año de la tesis", null=True, editable=False)
    referencia = models.CharField(
        "enlace o referencia de la tesis", max_length=MAX_REFERENCIA, blank=True, editable=False
    )

    class Meta:
        ordering: ClassVar[list[str]] = ["id"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=Q(estado__in=list(ETIQUETAS_ESTADO_PARTE)), name="parte_estado_valido"
            ),
            models.CheckConstraint(
                condition=Q(estado=EstadoParte.RESUELTA.value)
                | (Q(anio_resuelta__isnull=True) & Q(referencia="")),
                name="parte_constancia_solo_resuelta",
            ),
            models.CheckConstraint(
                condition=Q(nivel="") | Q(nivel__in=Nivel.values), name="parte_nivel_valido"
            ),
        ]

    def __str__(self) -> str:
        return self.titulo

    @property
    def enlace(self) -> str:
        """La referencia si es una dirección web; vacío si es una cita en texto."""
        return self.referencia if es_enlace(self.referencia) else ""


class Solicitud(models.Model):
    """Quien pide una parte libre como tema de tesis. Se acepta una sola por parte."""

    # PROTECT: una parte con solicitudes guarda historia y no se borra.
    parte = models.ForeignKey(Parte, on_delete=models.PROTECT, related_name="solicitudes")
    solicitante = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="solicitudes_de_tesis",
        editable=False,
    )
    titulo_tesis = models.CharField("título de la tesis", max_length=MAX_TITULO)
    tutor = models.CharField(max_length=MAX_NOMBRE)
    segundo_nombre = models.CharField(
        "segundo nombre (tesis en dúo)", max_length=MAX_NOMBRE, blank=True
    )
    estado = models.CharField(
        max_length=MAX_ESTADO,
        choices=ETIQUETAS_ESTADO_SOLICITUD,
        default=EstadoSolicitud.PENDIENTE.value,
        editable=False,
    )
    creado = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering: ClassVar[list[str]] = ["creado", "id"]
        verbose_name = "solicitud de tesis"
        verbose_name_plural = "solicitudes de tesis"
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=Q(estado__in=list(ETIQUETAS_ESTADO_SOLICITUD)),
                name="solicitud_estado_valido",
            ),
            # Solo una tesis por parte, aunque dos revisores acepten a la vez.
            models.UniqueConstraint(
                fields=["parte"],
                condition=Q(estado=EstadoSolicitud.ACEPTADA.value),
                name="solicitud_una_aceptada_por_parte",
            ),
            # Un doble envío del formulario no duplica la solicitud.
            models.UniqueConstraint(
                fields=["parte", "solicitante"],
                condition=Q(estado=EstadoSolicitud.PENDIENTE.value),
                name="solicitud_una_pendiente_por_persona",
            ),
        ]

    def __str__(self) -> str:
        return self.titulo_tesis


class ProblemaTematica(models.Model):
    """Tabla explícita para proteger la temática: un problema público debe conservar alguna."""

    problema = models.ForeignKey(Problema, on_delete=models.CASCADE)
    tematica = models.ForeignKey(Tematica, on_delete=models.PROTECT)

    class Meta:
        verbose_name = "temática del problema"
        verbose_name_plural = "temáticas del problema"
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["problema", "tematica"], name="problema_tematica_unica"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.problema_id}-{self.tematica_id}"


class Evento(models.Model):
    """Historial con fecha, hora y persona. Solo se añade: nada lo edita ni lo borra.

    El envío no se guarda aquí: es `Problema.creado`.
    """

    class Tipo(models.TextChoices):
        ASIGNADA = "asignada", "Asignada"
        SIN_ASIGNAR = "sin_asignar", "Quedó sin asignar"
        CORREGIDA = "corregida", "Corregida por el autor"
        APROBADA = "aprobada", "Aprobada"
        DEVUELTA = "devuelta", "Devuelta al autor"
        RECHAZADA = "rechazada", "Rechazada"
        FUSIONADA = "fusionada", "Fusionada"
        SEGUIMIENTO = "seguimiento", "Seguimiento"
        TESIS_SOLICITADA = "tesis_solicitada", "Tesis solicitada"
        TESIS_ACEPTADA = "tesis_aceptada", "Tesis aceptada"
        TESIS_RECHAZADA = "tesis_rechazada", "Tesis rechazada"
        PARTE_LIBERADA = "parte_liberada", "Parte liberada"
        PARTE_RESUELTA = "parte_resuelta", "Parte resuelta"
        ADJUNTO_SUBIDO = "adjunto_subido", "Documento añadido"
        ADJUNTO_QUITADO = "adjunto_quitado", "Documento quitado"

    problema = models.ForeignKey(Problema, on_delete=models.CASCADE, related_name="eventos")
    tipo = models.CharField(max_length=MAX_ESTADO, choices=Tipo.choices)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    destinatario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="+",
        null=True,
        blank=True,
    )
    detalle = models.CharField(max_length=MAX_NOMBRE, blank=True)
    momento = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering: ClassVar[list[str]] = ["momento", "id"]

    def __str__(self) -> str:
        return f"{self.problema_id}-{self.tipo}"


def ruta_adjunto(_instancia: "Adjunto", nombre: str) -> str:
    # El nombre del cliente no decide la ruta; el original se guarda aparte para mostrarlo.
    return f"{CARPETA_ADJUNTOS}/{uuid.uuid4().hex}{PurePosixPath(nombre).suffix.lower()}"


class Adjunto(models.Model):
    problema = models.ForeignKey(Problema, on_delete=models.CASCADE, related_name="adjuntos")
    archivo = models.FileField(upload_to=ruta_adjunto)
    nombre_original = models.CharField(max_length=MAX_NOMBRE_ARCHIVO)
    # Lo que añade quien revisa no lo puede quitar el autor al corregir.
    de_revision = models.BooleanField(default=False, editable=False)

    class Meta:
        ordering: ClassVar[list[str]] = ["id"]

    def __str__(self) -> str:
        return self.nombre_original
