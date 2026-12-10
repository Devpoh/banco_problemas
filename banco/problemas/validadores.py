"""Reglas de los adjuntos. Puro: recibe nombre, tamaño y bytes ya leídos."""

import io
import zipfile
from pathlib import PurePosixPath

MAX_ADJUNTOS = 3
MAX_MB_ADJUNTO = 10
BYTES_POR_MB = 1024 * 1024
MAX_BYTES_ADJUNTO = MAX_MB_ADJUNTO * BYTES_POR_MB

FIRMA_PDF = b"%PDF-"
FIRMA_PNG = b"\x89PNG\r\n\x1a\n"
FIRMA_JPG = b"\xff\xd8\xff"
FIRMA_ZIP = b"PK\x03\x04"
FIRMAS = {
    ".pdf": FIRMA_PDF,
    ".png": FIRMA_PNG,
    ".jpg": FIRMA_JPG,
    ".jpeg": FIRMA_JPG,
    ".docx": FIRMA_ZIP,
}
EXTENSION_DOCX = ".docx"
# Los nombres dentro de un DOCX no distinguen mayúsculas: se comparan en minúsculas.
ENTRADAS_DOCX = frozenset({"[content_types].xml", "word/document.xml"})
ENTRADA_MACROS = "word/vbaproject.bin"

ERROR_CANTIDAD = f"Se admiten como máximo {MAX_ADJUNTOS} adjuntos por problema."
ERROR_VACIO = "El archivo está vacío."
ERROR_TAMANO = f"Cada adjunto puede pesar como máximo {MAX_MB_ADJUNTO} MB."
ERROR_TIPO = "Solo se admiten archivos PDF, DOCX, PNG o JPG."
ERROR_CONTENIDO = "El contenido del archivo no corresponde a su tipo."
ERROR_PROYECTO = "El proyecto elegido no pertenece a la institución del problema."
ERROR_INSTITUCION_CON_UNIDAS = (
    "Esta propuesta tiene otras unidas a ella: no puede cambiar de institución."
)
ERROR_TITULO_TESIS = "Indica el título de tu tesis."
ERROR_TUTOR = "Indica quién será tu tutor."
# Antes de este año no hay tesis registrables en el portal; evita errores de tecleo.
MIN_ANIO_TESIS = 1990
MAX_REFERENCIA = 300
PREFIJOS_ENLACE = ("http://", "https://")
ERROR_ANIO = f"Indica el año de la tesis, entre {MIN_ANIO_TESIS} y {{maximo}}."
ERROR_REFERENCIA = "Indica el enlace o la referencia de la tesis."
ERROR_REFERENCIA_LARGA = f"La referencia admite como máximo {MAX_REFERENCIA} caracteres."


class DatoInvalido(Exception):
    """Un dato no cumple las reglas; su texto se puede mostrar al usuario."""


class AdjuntoInvalido(DatoInvalido):
    """El adjunto no cumple las reglas."""


class InstitucionInvalida(DatoInvalido):
    """La institución elegida no se puede aplicar a este problema."""


def validar_proyecto(institucion_problema_id: int, institucion_proyecto_id: int | None) -> None:
    """Sin proyecto no hay nada que comprobar; con proyecto, debe ser de la misma institución."""
    if institucion_proyecto_id is not None and institucion_proyecto_id != institucion_problema_id:
        raise DatoInvalido(ERROR_PROYECTO)


def validar_datos_tesis(titulo_tesis: str, tutor: str) -> None:
    """El título y el tutor son obligatorios; el segundo nombre, no."""
    if not titulo_tesis.strip():
        raise DatoInvalido(ERROR_TITULO_TESIS)
    if not tutor.strip():
        raise DatoInvalido(ERROR_TUTOR)


def validar_datos_resolucion(anio: int | None, referencia: str, anio_actual: int) -> None:
    """Año entre `MIN_ANIO_TESIS` y el actual (que da quien llama) y referencia obligatoria."""
    if anio is None or not MIN_ANIO_TESIS <= anio <= anio_actual:
        raise DatoInvalido(ERROR_ANIO.format(maximo=anio_actual))
    referencia = referencia.strip()
    if not referencia:
        raise DatoInvalido(ERROR_REFERENCIA)
    if len(referencia) > MAX_REFERENCIA:
        raise DatoInvalido(ERROR_REFERENCIA_LARGA)


def es_enlace(referencia: str) -> bool:
    """Solo una dirección web se muestra como enlace: otro esquema podría ejecutar código."""
    return referencia.lower().startswith(PREFIJOS_ENLACE)


def validar_cambio_institucion(actual_id: int, nueva_id: int, *, tiene_unidas: bool) -> None:
    """Una fusión vive en una sola institución: la principal no se la lleva a otra."""
    if tiene_unidas and actual_id != nueva_id:
        raise InstitucionInvalida(ERROR_INSTITUCION_CON_UNIDAS)


def validar_cantidad(existentes: int, nuevos: int) -> None:
    if existentes + nuevos > MAX_ADJUNTOS:
        raise AdjuntoInvalido(ERROR_CANTIDAD)


def validar_tamano(tamano: int) -> None:
    """Se llama antes de leer el archivo, para no cargar en memoria uno enorme."""
    if tamano <= 0:
        raise AdjuntoInvalido(ERROR_VACIO)
    if tamano > MAX_BYTES_ADJUNTO:
        raise AdjuntoInvalido(ERROR_TAMANO)


def _es_docx(contenido: bytes) -> bool:
    # Solo se lee el índice del ZIP: sin descomprimir, una bomba ZIP no gasta memoria.
    try:
        with zipfile.ZipFile(io.BytesIO(contenido)) as archivo:
            nombres = {nombre.lower() for nombre in archivo.namelist()}
    except (zipfile.BadZipFile, ValueError, NotImplementedError):
        return False
    return nombres >= ENTRADAS_DOCX and ENTRADA_MACROS not in nombres


def validar_contenido(nombre: str, contenido: bytes) -> None:
    """Comprueba la extensión y que los bytes reales correspondan a ella."""
    extension = PurePosixPath(nombre).suffix.lower()
    firma = FIRMAS.get(extension)
    if firma is None:
        raise AdjuntoInvalido(ERROR_TIPO)
    if not contenido.startswith(firma):
        raise AdjuntoInvalido(ERROR_CONTENIDO)
    if extension == EXTENSION_DOCX and not _es_docx(contenido):
        raise AdjuntoInvalido(ERROR_CONTENIDO)
