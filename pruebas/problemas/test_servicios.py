"""Proponer y corregir: lo que se guarda, lo que se rechaza sin dejar rastro y los avisos."""

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from allauth.account.models import EmailAddress
from django.core import mail
from django.core.exceptions import PermissionDenied
from django.http import Http404

from banco.cuentas.models import Usuario
from banco.cuentas.roles import Rol
from banco.problemas import correos
from banco.problemas.flujo import Estado, TransicionInvalida
from banco.problemas.models import Adjunto, Parte, Problema
from banco.problemas.servicios import corregir, correo_verificado, proponer, validar_archivos
from banco.problemas.servicios_partes import FilaParte
from banco.problemas.validadores import (
    ERROR_CANTIDAD,
    ERROR_CONTENIDO,
    ERROR_INSTITUCION_CON_UNIDAS,
    ERROR_PROYECTO,
    ERROR_VACIO,
    DatoInvalido,
)
from pruebas.problemas.ayudas import (
    PNG,
    crear_autor,
    crear_institucion,
    crear_investigador,
    crear_problema,
    crear_proyecto,
    datos_de,
    pdf,
)

pytestmark = pytest.mark.django_db
URL = "https://banco.ejemplo.cu/problemas/mis-propuestas/"


def archivos_en(carpeta: Path) -> list[Path]:
    return [ruta for ruta in carpeta.rglob("*") if ruta.is_file()]


def devuelta_de(autor: Usuario, archivos: int = 0, **cambios: Any) -> Problema:
    problema = proponer(autor, datos_de(**cambios), [pdf() for _ in range(archivos)], URL)
    Problema.objects.filter(pk=problema.pk).update(estado=Estado.DEVUELTA, motivo="Falta contexto")
    problema.refresh_from_db()
    return problema


# --- corregir una principal con propuestas unidas ---


def test_corregir_una_principal_no_la_cambia_de_institucion() -> None:
    autor = crear_autor()
    principal = devuelta_de(autor)
    unida = proponer(crear_autor("berta@ejemplo.cu"), datos_de(), [], URL)
    Problema.objects.filter(pk=unida.pk).update(estado=Estado.FUSIONADA, fusionado_en=principal)
    otra = crear_institucion("Otra universidad")
    with pytest.raises(DatoInvalido) as error:
        corregir(principal.pk, autor, datos_de(institucion=otra), [], [], URL)
    assert str(error.value) == ERROR_INSTITUCION_CON_UNIDAS
    principal.refresh_from_db()
    assert principal.institucion != otra
    assert principal.estado == Estado.DEVUELTA


def test_corregir_una_principal_sin_cambiar_de_institucion_pasa() -> None:
    autor = crear_autor()
    principal = devuelta_de(autor)
    unida = proponer(crear_autor("berta@ejemplo.cu"), datos_de(), [], URL)
    Problema.objects.filter(pk=unida.pk).update(estado=Estado.FUSIONADA, fusionado_en=principal)
    corregir(principal.pk, autor, datos_de(titulo="Corregido"), [], [], URL)
    principal.refresh_from_db()
    assert principal.estado == Estado.PENDIENTE
    assert principal.titulo == "Corregido"


def test_corregir_sin_unidas_puede_cambiar_de_institucion() -> None:
    autor = crear_autor()
    problema = devuelta_de(autor)
    otra = crear_institucion("Otra universidad")
    corregir(problema.pk, autor, datos_de(institucion=otra), [], [], URL)
    problema.refresh_from_db()
    assert problema.institucion == otra


# --- a quién vuelve lo corregido ---


def test_una_corregida_vuelve_a_quien_la_tenia() -> None:
    autor = crear_autor()
    problema = devuelta_de(autor)
    revisor = crear_investigador(problema.institucion)
    Problema.objects.filter(pk=problema.pk).update(asignado=revisor)
    corregir(problema.pk, autor, datos_de(titulo="Corregido"), [], [], URL)
    problema.refresh_from_db()
    assert problema.asignado == revisor


def test_al_cambiar_de_institucion_la_corregida_queda_sin_asignar() -> None:
    autor = crear_autor()
    problema = devuelta_de(autor)
    revisor = crear_investigador(problema.institucion)
    Problema.objects.filter(pk=problema.pk).update(asignado=revisor)
    otra = crear_institucion("Otra universidad")
    corregir(problema.pk, autor, datos_de(institucion=otra), [], [], URL)
    problema.refresh_from_db()
    assert problema.asignado is None


# --- proponer ---


def test_proponer_crea_una_propuesta_pendiente_del_autor(media_temporal: Path) -> None:
    autor = crear_autor()
    problema = proponer(autor, datos_de(anonimo=True), [pdf(), pdf("imagen.png", PNG)], URL)
    problema.refresh_from_db()
    assert problema.autor == autor
    assert problema.estado == Estado.PENDIENTE
    assert not problema.partes.exists()
    assert problema.motivo == ""
    assert problema.anonimo is True
    assert problema.titulo == "Detección de años atípicos"
    assert [a.nombre_original for a in problema.adjuntos.all()] == ["informe.pdf", "imagen.png"]
    assert len(archivos_en(media_temporal)) == 2


def test_proponer_acepta_proyecto_de_la_misma_institucion() -> None:
    institucion = crear_institucion()
    proyecto = crear_proyecto(institucion)
    problema = proponer(
        crear_autor(), datos_de(institucion=institucion, proyecto=proyecto), [], URL
    )
    assert problema.proyecto == proyecto


def test_proponer_con_proyecto_de_otra_institucion_falla_y_no_guarda_nada(
    media_temporal: Path, django_capture_on_commit_callbacks: Callable[..., Any]
) -> None:
    proyecto = crear_proyecto(crear_institucion("Otra universidad"))
    with (
        django_capture_on_commit_callbacks(execute=True) as avisos,
        pytest.raises(DatoInvalido) as error,
    ):
        proponer(crear_autor(), datos_de(proyecto=proyecto), [pdf()], URL)
    assert str(error.value) == ERROR_PROYECTO
    assert Problema.objects.count() == 0
    assert archivos_en(media_temporal) == []
    assert avisos == []


def test_proponer_con_cuatro_adjuntos_falla_y_no_guarda_nada(media_temporal: Path) -> None:
    with pytest.raises(DatoInvalido) as error:
        proponer(crear_autor(), datos_de(), [pdf() for _ in range(4)], URL)
    assert str(error.value) == ERROR_CANTIDAD
    assert Problema.objects.count() == 0
    assert archivos_en(media_temporal) == []


def test_proponer_con_tres_adjuntos_pasa() -> None:
    problema = proponer(crear_autor(), datos_de(), [pdf() for _ in range(3)], URL)
    assert problema.adjuntos.count() == 3


def test_validar_un_adjunto_lo_deja_rebobinado() -> None:
    archivo = pdf()
    validar_archivos([archivo], existentes=0)
    assert archivo.read() == pdf().read()


def test_proponer_con_un_adjunto_malo_no_guarda_ni_los_buenos(media_temporal: Path) -> None:
    falso = pdf("falso.pdf", b"MZ\x90\x00 no es un PDF")
    with pytest.raises(DatoInvalido) as error:
        proponer(crear_autor(), datos_de(), [pdf(), falso], URL)
    assert str(error.value) == ERROR_CONTENIDO
    assert Problema.objects.count() == 0
    assert Adjunto.objects.count() == 0
    assert archivos_en(media_temporal) == []


def test_proponer_con_adjunto_vacio_falla() -> None:
    with pytest.raises(DatoInvalido) as error:
        proponer(crear_autor(), datos_de(), [pdf(contenido=b"")], URL)
    assert str(error.value) == ERROR_VACIO


def test_proponer_ignora_campos_que_no_son_de_la_propuesta() -> None:
    otra = crear_autor("otra@ejemplo.cu")
    problema = proponer(
        crear_autor(),
        datos_de(estado="disponible", autor=otra, nivel="doctorado", motivo="x"),
        [],
        URL,
    )
    assert problema.estado == Estado.PENDIENTE
    assert problema.autor.email == "ana@ejemplo.cu"
    assert not problema.partes.exists()


def test_proponer_avisa_solo_al_autor_al_confirmar(
    django_capture_on_commit_callbacks: Callable[..., Any],
) -> None:
    autor = crear_autor(first_name="Ana", last_name="Pérez")
    with django_capture_on_commit_callbacks(execute=True):
        proponer(autor, datos_de(), [], URL)
    assert len(mail.outbox) == 1
    aviso = mail.outbox[0]
    assert aviso.to == ["ana@ejemplo.cu"]
    assert aviso.subject == "Recibimos tu propuesta: Detección de años atípicos"
    assert "Hola Ana," in aviso.body
    assert URL in aviso.body


def test_proponer_no_envia_el_aviso_antes_de_confirmar(
    django_capture_on_commit_callbacks: Callable[..., Any],
) -> None:
    with django_capture_on_commit_callbacks(execute=False) as avisos:
        proponer(crear_autor(), datos_de(), [], URL)
    assert len(avisos) == 1
    assert mail.outbox == []


def test_un_fallo_de_correo_se_registra_y_no_revierte_la_propuesta(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    django_capture_on_commit_callbacks: Callable[..., Any],
) -> None:
    def romper(*_args: Any, **_kwargs: Any) -> None:
        raise OSError("sin conexión")

    monkeypatch.setattr(correos, "send_mail", romper)
    with caplog.at_level(logging.ERROR), django_capture_on_commit_callbacks(execute=True):
        problema = proponer(crear_autor(), datos_de(), [], URL)
    assert Problema.objects.filter(pk=problema.pk).exists()
    assert f"No se pudo enviar el aviso del problema {problema.pk}" in caplog.text


def test_un_titulo_con_saltos_de_linea_no_rompe_el_asunto(
    django_capture_on_commit_callbacks: Callable[..., Any],
) -> None:
    with django_capture_on_commit_callbacks(execute=True):
        proponer(crear_autor(), datos_de(titulo="Una\r\nBcc: otro@ejemplo.cu"), [], URL)
    assert len(mail.outbox) == 1
    assert mail.outbox[0].subject == "Recibimos tu propuesta: Una Bcc: otro@ejemplo.cu"
    assert mail.outbox[0].bcc == []


def test_aviso_sin_nombre_saluda_sin_nombre(
    django_capture_on_commit_callbacks: Callable[..., Any],
) -> None:
    # Hoy no se propone sin nombre, pero quedan propuestas de cuentas que no lo tienen.
    problema = crear_problema(crear_autor(first_name=""))
    with django_capture_on_commit_callbacks(execute=True):
        correos.avisar_propuesta_recibida(problema.pk, URL, corregida=False)
    assert mail.outbox[0].body.startswith("Hola,\n")


def test_aviso_de_un_problema_que_ya_no_existe_no_envia_nada() -> None:
    correos.avisar_propuesta_recibida(999_999, URL, corregida=False)
    assert mail.outbox == []


# --- corregir ---


def test_corregir_devuelve_la_propuesta_a_pendiente_con_los_cambios(
    django_capture_on_commit_callbacks: Callable[..., Any],
) -> None:
    autor = crear_autor(first_name="Ana", last_name="Pérez")
    problema = devuelta_de(autor)
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        corregir(problema.pk, autor, datos_de(titulo="Título corregido"), [], [], URL)
    problema.refresh_from_db()
    assert problema.estado == Estado.PENDIENTE
    assert problema.motivo == ""
    assert problema.titulo == "Título corregido"
    assert len(mail.outbox) == 1
    assert mail.outbox[0].subject == "Recibimos tu corrección: Título corregido"
    assert mail.outbox[0].to == ["ana@ejemplo.cu"]


def test_corregir_cambia_el_proyecto_y_exige_la_misma_institucion() -> None:
    autor = crear_autor()
    problema = devuelta_de(autor)
    ajeno = crear_proyecto(crear_institucion("Otra universidad"))
    with pytest.raises(DatoInvalido):
        corregir(problema.pk, autor, datos_de(proyecto=ajeno), [], [], URL)
    problema.refresh_from_db()
    assert problema.estado == Estado.DEVUELTA
    assert problema.proyecto is None


def test_corregir_no_toca_estado_ni_motivo_si_falla_un_adjunto() -> None:
    autor = crear_autor()
    problema = devuelta_de(autor)
    with pytest.raises(DatoInvalido):
        corregir(problema.pk, autor, datos_de(titulo="Otro"), [pdf("x.pdf", b"mal")], [], URL)
    problema.refresh_from_db()
    assert problema.estado == Estado.DEVUELTA
    assert problema.motivo == "Falta contexto"
    assert problema.titulo == "Detección de años atípicos"


def test_corregir_una_propuesta_ajena_esta_prohibido() -> None:
    problema = devuelta_de(crear_autor())
    intruso = crear_autor("intruso@ejemplo.cu")
    with pytest.raises(PermissionDenied):
        corregir(problema.pk, intruso, datos_de(), [], [], URL)
    problema.refresh_from_db()
    assert problema.estado == Estado.DEVUELTA


def test_un_investigador_de_la_institucion_no_corrige_por_el_autor() -> None:
    problema = devuelta_de(crear_autor())
    revisor = crear_autor(
        "revisor@ejemplo.cu", rol=Rol.INVESTIGADOR, institucion=problema.institucion
    )
    with pytest.raises(PermissionDenied):
        corregir(problema.pk, revisor, datos_de(), [], [], URL)


@pytest.mark.parametrize(
    "estado",
    [Estado.PENDIENTE, Estado.DISPONIBLE, Estado.RECHAZADA, Estado.EN_DESARROLLO, Estado.RESUELTO],
)
def test_solo_se_corrige_una_propuesta_devuelta(estado: Estado) -> None:
    autor = crear_autor()
    problema = devuelta_de(autor)
    Problema.objects.filter(pk=problema.pk).update(estado=estado, motivo="Motivo")
    with pytest.raises(PermissionDenied):
        corregir(problema.pk, autor, datos_de(), [], [], URL)


def test_corregir_un_problema_inexistente_da_404() -> None:
    with pytest.raises(Http404):
        corregir(999_999, crear_autor(), datos_de(), [], [], URL)


def test_corregir_pasa_por_la_regla_de_transiciones(monkeypatch: pytest.MonkeyPatch) -> None:
    autor = crear_autor()
    problema = devuelta_de(autor)

    def negar(*_args: Any, **_kwargs: Any) -> None:
        raise TransicionInvalida("no")

    monkeypatch.setattr("banco.problemas.servicios.validar_transicion", negar)
    with pytest.raises(TransicionInvalida):
        corregir(problema.pk, autor, datos_de(), [], [], URL)
    problema.refresh_from_db()
    assert problema.estado == Estado.DEVUELTA


def test_corregir_quita_y_agrega_adjuntos_y_borra_el_archivo_al_confirmar(
    media_temporal: Path, django_capture_on_commit_callbacks: Callable[..., Any]
) -> None:
    autor = crear_autor()
    problema = devuelta_de(autor, archivos=2)
    primero, segundo = list(problema.adjuntos.all())
    ruta_quitada = media_temporal / primero.archivo.name
    assert ruta_quitada.exists()
    with django_capture_on_commit_callbacks(execute=True):
        corregir(problema.pk, autor, datos_de(), [pdf("nuevo.pdf")], [primero.pk], URL)
    assert [a.nombre_original for a in problema.adjuntos.all()] == [
        segundo.nombre_original,
        "nuevo.pdf",
    ]
    assert not ruta_quitada.exists()
    assert len(archivos_en(media_temporal)) == 2


def test_corregir_no_borra_el_archivo_si_la_transaccion_no_se_confirma(
    media_temporal: Path, django_capture_on_commit_callbacks: Callable[..., Any]
) -> None:
    autor = crear_autor()
    problema = devuelta_de(autor, archivos=1)
    adjunto = problema.adjuntos.get()
    with django_capture_on_commit_callbacks(execute=False):
        corregir(problema.pk, autor, datos_de(), [], [adjunto.pk], URL)
    assert (media_temporal / adjunto.archivo.name).exists()


def test_corregir_cuenta_los_adjuntos_que_se_quitan_para_el_limite() -> None:
    autor = crear_autor()
    problema = devuelta_de(autor, archivos=3)
    ids = [adjunto.pk for adjunto in problema.adjuntos.all()]
    with pytest.raises(DatoInvalido) as error:
        corregir(problema.pk, autor, datos_de(), [pdf(), pdf()], ids[:1], URL)
    assert str(error.value) == ERROR_CANTIDAD
    assert problema.adjuntos.count() == 3
    corregir(problema.pk, autor, datos_de(), [pdf(), pdf()], ids[:2], URL)
    assert problema.adjuntos.count() == 3


def test_corregir_ignora_ids_de_adjuntos_de_otro_problema() -> None:
    autor = crear_autor()
    problema = devuelta_de(autor)
    ajeno = proponer(crear_autor("otro@ejemplo.cu"), datos_de(), [pdf()], URL)
    adjunto_ajeno = ajeno.adjuntos.get()
    corregir(problema.pk, autor, datos_de(), [], [adjunto_ajeno.pk], URL)
    assert ajeno.adjuntos.count() == 1


def test_corregir_no_quita_un_documento_de_quien_revisa() -> None:
    autor = crear_autor()
    problema = devuelta_de(autor, archivos=1)
    del_revisor = Adjunto.objects.create(
        problema=problema, archivo=pdf(), nombre_original="guía.pdf", de_revision=True
    )
    propio = problema.adjuntos.get(de_revision=False)
    corregir(problema.pk, autor, datos_de(), [], [propio.pk, del_revisor.pk], URL)
    assert list(problema.adjuntos.all()) == [del_revisor]


# --- correo verificado ---


def registrar_correo(usuario: Usuario, *, verificado: bool, correo: str | None = None) -> None:
    EmailAddress.objects.create(
        user=usuario, email=correo or usuario.email, verified=verificado, primary=True
    )


def test_correo_verificado_con_correo_confirmado() -> None:
    autor = crear_autor()
    registrar_correo(autor, verificado=True)
    assert correo_verificado(autor) is True


def test_correo_verificado_ignora_mayusculas() -> None:
    autor = crear_autor()
    registrar_correo(autor, verificado=True, correo="ANA@EJEMPLO.CU")
    assert correo_verificado(autor) is True


def test_correo_no_confirmado_no_cuenta() -> None:
    autor = crear_autor()
    registrar_correo(autor, verificado=False)
    assert correo_verificado(autor) is False


def test_sin_registro_de_correo_no_cuenta() -> None:
    assert correo_verificado(crear_autor()) is False


def test_confirmar_otro_correo_no_verifica_el_actual() -> None:
    autor = crear_autor()
    registrar_correo(autor, verificado=True, correo="viejo@ejemplo.cu")
    assert correo_verificado(autor) is False


def test_el_correo_verificado_de_otro_usuario_no_cuenta() -> None:
    autor = crear_autor()
    registrar_correo(crear_autor("otro@ejemplo.cu"), verificado=True, correo=autor.email)
    assert correo_verificado(autor) is False


def test_proponer_guarda_las_partes_sugeridas_libres_y_sin_clasificar() -> None:
    problema = proponer(
        crear_autor(),
        datos_de(),
        [],
        URL,
        [
            FilaParte(id=None, titulo="Datos", descripcion="Recolectarlos"),
            FilaParte(id=None, titulo="Modelo", nivel="maestria"),
        ],
    )
    assert [(p.titulo, p.nivel, p.estado) for p in problema.partes.all()] == [
        ("Datos", "", "libre"),
        ("Modelo", "maestria", "libre"),
    ]


def test_proponer_sin_partes_no_crea_ninguna() -> None:
    assert not proponer(crear_autor(), datos_de(), [], URL).partes.exists()


def test_si_un_adjunto_falla_no_quedan_partes_a_medias() -> None:
    with pytest.raises(DatoInvalido):
        proponer(
            crear_autor(), datos_de(), [pdf(contenido=b"")], URL, [FilaParte(id=None, titulo="X")]
        )
    assert not Parte.objects.exists()


def test_sin_nombre_completo_no_se_propone_ni_se_corrige() -> None:
    autor = crear_autor(last_name="Pérez")
    problema = crear_problema(autor, estado=Estado.DEVUELTA, motivo="Falta contexto")
    with pytest.raises(PermissionDenied):
        proponer(autor, datos_de(), [], URL)
    with pytest.raises(PermissionDenied):
        corregir(problema.pk, autor, datos_de(titulo="Otro título"), [], [], URL)
    assert list(Problema.objects.values_list("estado", flat=True)) == [Estado.DEVUELTA]
