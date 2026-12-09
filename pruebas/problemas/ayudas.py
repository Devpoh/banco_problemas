"""Constructores pequeños que comparten los tests de problemas."""

from typing import Any

from django.core.files.uploadedfile import SimpleUploadedFile

from banco.cuentas.models import Institucion, Usuario
from banco.problemas.flujo import ESTADOS_CON_MOTIVO, ESTADOS_PUBLICOS, Estado
from banco.problemas.models import Nivel, Problema, Proyecto, Tematica

CLAVE = "Clave-de-prueba-2026"
PDF = b"%PDF-1.7\n%contenido"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 8


def pdf(nombre: str = "informe.pdf", contenido: bytes = PDF) -> SimpleUploadedFile:
    return SimpleUploadedFile(nombre, contenido)


def crear_institucion(nombre: str = "Universidad de Ñames", **campos: Any) -> Institucion:
    return Institucion.objects.get_or_create(nombre=nombre, defaults={"siglas": "UÑ", **campos})[0]


def crear_autor(correo: str = "ana@ejemplo.cu", **campos: Any) -> Usuario:
    return Usuario.objects.create_user(correo, CLAVE, **campos)


def crear_proyecto(institucion: Institucion) -> Proyecto:
    tematica = Tematica.objects.get_or_create(nombre="Señales", defaults={"slug": "senales"})[0]
    return Proyecto.objects.create(nombre="Proyecto", tematica=tematica, institucion=institucion)


def datos_de(**cambios: Any) -> dict[str, Any]:
    """Los datos que `servicios` espera, con objetos ya resueltos como los deja un formulario."""
    datos: dict[str, Any] = {
        "titulo": "Detección de años atípicos",
        "descripcion": "Descripción del problema",
        "justificacion": "Por qué importa",
        "palabras_clave": "datos, señales",
        "entidad_beneficiaria": "UCI",
        "institucion": crear_institucion(),
        "proyecto": None,
        "anonimo": False,
    }
    return {**datos, **cambios}


def crear_problema(autor: Usuario, **campos: Any) -> Problema:
    datos: dict[str, Any] = {
        "titulo": "Detección de años atípicos",
        "descripcion": "Descripción",
        "justificacion": "Impacto",
        "palabras_clave": "datos, señales",
        "entidad_beneficiaria": "UCI",
        "institucion": crear_institucion(),
        **campos,
    }
    return Problema.objects.create(autor=autor, **datos)


def crear_tematica(nombre: str = "Señales", slug: str = "senales") -> Tematica:
    return Tematica.objects.get_or_create(nombre=nombre, defaults={"slug": slug})[0]


def en_estado(autor: Usuario, estado: str, **campos: Any) -> Problema:
    """Un problema que ya cumple las reglas de la base para estar en ese estado."""
    extra: dict[str, Any] = {}
    if estado in ESTADOS_PUBLICOS:
        extra["nivel"] = Nivel.MAESTRIA
    if estado in ESTADOS_CON_MOTIVO:
        extra["motivo"] = "Motivo previo"
    if estado == Estado.FUSIONADA:
        correo = f"principal-{Problema.objects.count()}@ejemplo.cu"
        extra["fusionado_en"] = crear_problema(crear_autor(correo), **campos)
    problema = crear_problema(autor, estado=estado, **{**extra, **campos})
    if estado in ESTADOS_PUBLICOS:
        problema.tematicas.add(crear_tematica())
    return problema
