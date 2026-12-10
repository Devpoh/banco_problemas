"""Adjuntos: cantidad, tamaño justo en el borde y contenido real frente a la extensión."""

import io
import zipfile

import pytest

from banco.problemas.validadores import (
    ERROR_ANIO,
    ERROR_CANTIDAD,
    ERROR_CONTENIDO,
    ERROR_INSTITUCION_CON_UNIDAS,
    ERROR_PROYECTO,
    ERROR_REFERENCIA,
    ERROR_REFERENCIA_LARGA,
    ERROR_TAMANO,
    ERROR_TIPO,
    ERROR_TITULO_TESIS,
    ERROR_TUTOR,
    ERROR_VACIO,
    MAX_REFERENCIA,
    MIN_ANIO_TESIS,
    AdjuntoInvalido,
    DatoInvalido,
    InstitucionInvalida,
    es_enlace,
    validar_cambio_institucion,
    validar_cantidad,
    validar_contenido,
    validar_datos_resolucion,
    validar_datos_tesis,
    validar_proyecto,
    validar_tamano,
)

ANIO_ACTUAL = 2026
DIEZ_MB = 10 * 1024 * 1024
PDF = b"%PDF-1.7\n%contenido"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 8
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 8
ENTRADAS_DOCX = ("[Content_Types].xml", "word/document.xml")
OFFSET_VERSION_EXTRACCION = 6  # dentro de una entrada del índice central del ZIP


def crear_zip(*nombres: str) -> bytes:
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w") as archivo:
        for nombre in nombres:
            archivo.writestr(nombre, "<x/>")
    return salida.getvalue()


DOCX = crear_zip(*ENTRADAS_DOCX)


def test_con_unidas_no_se_cambia_de_institucion() -> None:
    with pytest.raises(InstitucionInvalida) as error:
        validar_cambio_institucion(1, 2, tiene_unidas=True)
    assert str(error.value) == ERROR_INSTITUCION_CON_UNIDAS
    assert isinstance(error.value, DatoInvalido)


def test_con_unidas_se_puede_conservar_la_institucion() -> None:
    validar_cambio_institucion(1, 1, tiene_unidas=True)


@pytest.mark.parametrize("nueva", [1, 2])
def test_sin_unidas_la_institucion_es_libre(nueva: int) -> None:
    validar_cambio_institucion(1, nueva, tiene_unidas=False)


def error_de(nombre: str, contenido: bytes) -> str:
    with pytest.raises(AdjuntoInvalido) as error:
        validar_contenido(nombre, contenido)
    return str(error.value)


@pytest.mark.parametrize(("existentes", "nuevos"), [(0, 0), (0, 1), (0, 3), (2, 1), (3, 0)])
def test_hasta_tres_adjuntos_pasan(existentes: int, nuevos: int) -> None:
    validar_cantidad(existentes, nuevos)


@pytest.mark.parametrize(("existentes", "nuevos"), [(3, 1), (2, 2), (0, 4), (1, 3)])
def test_cuarto_adjunto_falla(existentes: int, nuevos: int) -> None:
    with pytest.raises(AdjuntoInvalido) as error:
        validar_cantidad(existentes, nuevos)
    assert str(error.value) == ERROR_CANTIDAD


@pytest.mark.parametrize("tamano", [1, DIEZ_MB - 1, DIEZ_MB])
def test_tamano_hasta_diez_mb_exactos_pasa(tamano: int) -> None:
    validar_tamano(tamano)


def test_un_byte_mas_de_diez_mb_falla() -> None:
    with pytest.raises(AdjuntoInvalido) as error:
        validar_tamano(DIEZ_MB + 1)
    assert str(error.value) == ERROR_TAMANO


@pytest.mark.parametrize("tamano", [0, -1])
def test_archivo_vacio_falla(tamano: int) -> None:
    with pytest.raises(AdjuntoInvalido) as error:
        validar_tamano(tamano)
    assert str(error.value) == ERROR_VACIO


@pytest.mark.parametrize(
    ("nombre", "contenido"),
    [
        ("tesis.pdf", PDF),
        ("TESIS.PDF", PDF),
        ("Año de la señal.pdf", PDF),
        ("captura.png", PNG),
        ("foto.jpg", JPG),
        ("foto.JPEG", JPG),
        ("informe.docx", DOCX),
        ("informe.v2.docx", DOCX),
    ],
)
def test_archivo_valido_pasa(nombre: str, contenido: bytes) -> None:
    validar_contenido(nombre, contenido)


@pytest.mark.parametrize(
    "nombre",
    [
        "virus.exe",
        "viejo.doc",
        "macro.docm",
        "tesis.pdf.exe",
        "pdf",
        ".pdf",
        "tesis.pdf ",
        "",
        "a.",
    ],
)
def test_extension_no_admitida_falla_aunque_el_contenido_sea_pdf(nombre: str) -> None:
    assert error_de(nombre, PDF) == ERROR_TIPO


@pytest.mark.parametrize(
    ("nombre", "contenido"),
    [
        ("falso.pdf", PNG),
        ("falso.png", JPG),
        ("falso.jpg", PDF),
        ("falso.jpeg", PNG),
        ("falso.docx", PDF),
        ("falso.pdf", DOCX),
        ("vacio.pdf", b""),
        ("corto.png", b"\x89PNG"),
        ("texto.pdf", b"  %PDF-1.7"),
    ],
)
def test_contenido_que_no_corresponde_falla(nombre: str, contenido: bytes) -> None:
    assert error_de(nombre, contenido) == ERROR_CONTENIDO


@pytest.mark.parametrize(
    "contenido",
    [
        b"PK\x03\x04 esto no es un zip",
        DOCX[: len(DOCX) // 2],
        crear_zip("otro.txt"),
        crear_zip("[Content_Types].xml"),
        crear_zip("word/document.xml"),
    ],
)
def test_docx_falso_o_incompleto_falla(contenido: bytes) -> None:
    assert error_de("informe.docx", contenido) == ERROR_CONTENIDO


def test_docx_con_nombre_interno_ilegible_falla_sin_romper() -> None:
    contenido = crear_zip(*ENTRADAS_DOCX, "aé.xml").replace("é".encode(), b"\xff\xff")
    assert error_de("informe.docx", contenido) == ERROR_CONTENIDO


def test_docx_con_version_de_zip_manipulada_falla_sin_romper() -> None:
    contenido = bytearray(DOCX)
    contenido[contenido.index(b"PK\x01\x02") + OFFSET_VERSION_EXTRACCION] = 0xFF
    assert error_de("informe.docx", bytes(contenido)) == ERROR_CONTENIDO


@pytest.mark.parametrize("macro", ["word/vbaProject.bin", "WORD/VBAPROJECT.BIN"])
def test_docx_con_macros_falla(macro: str) -> None:
    assert error_de("informe.docx", crear_zip(*ENTRADAS_DOCX, macro)) == ERROR_CONTENIDO


def test_docx_con_nombres_internos_en_mayusculas_pasa() -> None:
    validar_contenido("informe.docx", crear_zip("[CONTENT_TYPES].XML", "WORD/DOCUMENT.XML"))


def test_proyecto_de_la_misma_institucion_pasa() -> None:
    validar_proyecto(7, 7)


def test_sin_proyecto_pasa() -> None:
    validar_proyecto(7, None)


@pytest.mark.parametrize("institucion_proyecto", [0, 6, 8])
def test_proyecto_de_otra_institucion_falla(institucion_proyecto: int) -> None:
    with pytest.raises(DatoInvalido) as error:
        validar_proyecto(7, institucion_proyecto)
    assert str(error.value) == ERROR_PROYECTO


def test_adjunto_invalido_es_un_dato_invalido() -> None:
    assert issubclass(AdjuntoInvalido, DatoInvalido)


def test_una_tesis_con_titulo_y_tutor_es_valida() -> None:
    validar_datos_tesis("Detección de años atípicos", "Dra. Núñez")


@pytest.mark.parametrize("titulo", ["", "   ", "\n\t"])
def test_una_tesis_sin_titulo_no_es_valida(titulo: str) -> None:
    with pytest.raises(DatoInvalido) as error:
        validar_datos_tesis(titulo, "Dra. Núñez")
    assert str(error.value) == ERROR_TITULO_TESIS


@pytest.mark.parametrize("tutor", ["", "   ", "\n\t"])
def test_una_tesis_sin_tutor_no_es_valida(tutor: str) -> None:
    with pytest.raises(DatoInvalido) as error:
        validar_datos_tesis("Una tesis", tutor)
    assert str(error.value) == ERROR_TUTOR


# --- constancia de la solución ---


@pytest.mark.parametrize("anio", [MIN_ANIO_TESIS, 2000, ANIO_ACTUAL])
def test_un_anio_dentro_del_rango_es_valido(anio: int) -> None:
    validar_datos_resolucion(anio, "https://ejemplo.cu/tesis", ANIO_ACTUAL)


@pytest.mark.parametrize("anio", [None, MIN_ANIO_TESIS - 1, ANIO_ACTUAL + 1, 0])
def test_un_anio_fuera_del_rango_no_es_valido(anio: int | None) -> None:
    with pytest.raises(DatoInvalido) as error:
        validar_datos_resolucion(anio, "https://ejemplo.cu/tesis", ANIO_ACTUAL)
    assert str(error.value) == ERROR_ANIO.format(maximo=ANIO_ACTUAL)


@pytest.mark.parametrize("referencia", ["", "   ", "\n"])
def test_la_referencia_es_obligatoria(referencia: str) -> None:
    with pytest.raises(DatoInvalido) as error:
        validar_datos_resolucion(2025, referencia, ANIO_ACTUAL)
    assert str(error.value) == ERROR_REFERENCIA


def test_la_referencia_admite_el_maximo_justo_sin_contar_espacios_sobrantes() -> None:
    validar_datos_resolucion(2025, f"  {'ñ' * MAX_REFERENCIA}  ", ANIO_ACTUAL)


def test_una_referencia_mas_larga_que_el_maximo_no_es_valida() -> None:
    with pytest.raises(DatoInvalido) as error:
        validar_datos_resolucion(2025, "x" * (MAX_REFERENCIA + 1), ANIO_ACTUAL)
    assert str(error.value) == ERROR_REFERENCIA_LARGA


@pytest.mark.parametrize(
    "referencia",
    ["http://repositorio.cu/1", "https://repositorio.cu/tesis/42", "HTTPS://REPOSITORIO.CU"],
)
def test_una_direccion_web_es_un_enlace(referencia: str) -> None:
    assert es_enlace(referencia) is True


@pytest.mark.parametrize(
    "referencia",
    [
        "",
        "javascript:alert(1)",
        "data:text/html,hola",
        "ftp://repositorio.cu",
        "//repositorio.cu",
        "Biblioteca UCI, estante 3: https://repositorio.cu",
        "httpx://repositorio.cu",
    ],
)
def test_lo_demas_se_muestra_como_texto(referencia: str) -> None:
    assert es_enlace(referencia) is False
