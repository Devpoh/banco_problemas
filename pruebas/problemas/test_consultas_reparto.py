"""Reparto: lo que falta por asignar, a quién se puede, y las fechas de cada paso."""

from datetime import UTC, datetime
from typing import Any

import pytest

from banco.cuentas.roles import Rol
from banco.problemas.consultas_reparto import (
    con_tiempos,
    destinatarios_de,
    historial_de,
    marcar_plazos,
    sin_asignar,
)
from banco.problemas.models import Evento, Problema
from banco.problemas.permisos import puede_recibir
from pruebas.problemas.ayudas import (
    crear_admin,
    crear_autor,
    crear_institucion,
    crear_investigador,
    crear_problema,
    en_estado,
)

pytestmark = pytest.mark.django_db


def momento(dia: int) -> datetime:
    return datetime(2026, 12, dia, 10, 0, tzinfo=UTC)


def anotar(problema: Problema, tipo: Evento.Tipo, dia: int) -> None:
    Evento.objects.create(problema=problema, tipo=tipo, actor=crear_admin(), momento=momento(dia))


def enviada_el(dia: int) -> Problema:
    problema = crear_problema(crear_autor())
    Problema.objects.filter(pk=problema.pk).update(creado=momento(dia))
    return problema


def fila(problema: Problema, ahora: int = 20) -> Any:
    filas = list(con_tiempos(Problema.objects.filter(pk=problema.pk)))
    marcar_plazos(filas, momento(ahora))
    return filas[0]


def test_sin_asignar_reune_lo_que_nadie_puede_revisar() -> None:
    propia = crear_institucion()
    autor = crear_autor()
    admin = crear_admin()
    investigador = crear_investigador(propia)
    baja = crear_autor("baja@ejemplo.cu", rol=Rol.INVESTIGADOR, institucion=propia, is_active=False)
    degradado = crear_autor("antes@ejemplo.cu", institucion=propia)
    mudado = crear_investigador(crear_institucion("Otra universidad"))
    sin_nadie = {
        crear_problema(autor, titulo="Nueva"),
        crear_problema(autor, titulo="De baja", asignado=baja),
        crear_problema(autor, titulo="Ya no revisa", asignado=degradado),
        crear_problema(autor, titulo="Cambió de sitio", asignado=mudado),
    }
    crear_problema(autor, titulo="Con investigador", asignado=investigador)
    crear_problema(autor, titulo="Con admin", asignado=admin)
    en_estado(autor, "disponible", titulo="Publicada sin nadie")
    assert set(sin_asignar()) == sin_nadie


def test_destinatarios_son_quienes_pueden_recibirla() -> None:
    propia = crear_institucion()
    problema = crear_problema(crear_autor(), institucion=propia)
    admin = crear_admin()
    investigador = crear_investigador(propia)
    crear_investigador(crear_institucion("Otra universidad"))
    crear_autor("baja@ejemplo.cu", rol=Rol.INVESTIGADOR, institucion=propia, is_active=False)
    crear_autor("miembro@ejemplo.cu", institucion=propia)
    assert set(destinatarios_de(problema)) == {admin, investigador}
    assert all(puede_recibir(persona, problema) for persona in destinatarios_de(problema))


def test_sin_eventos_la_espera_cuenta_desde_el_envio() -> None:
    datos = fila(enviada_el(1))
    assert datos.entro_en == momento(1)
    assert datos.asignada_en is None
    assert datos.revisada_en is None
    assert datos.atrasada is True


def test_a_los_pocos_dias_no_esta_atrasada() -> None:
    assert fila(enviada_el(1), ahora=10).atrasada is False


def test_cuenta_la_ultima_asignacion_y_la_ultima_correccion() -> None:
    problema = enviada_el(1)
    anotar(problema, Evento.Tipo.ASIGNADA, 3)
    anotar(problema, Evento.Tipo.ASIGNADA, 2)
    anotar(problema, Evento.Tipo.DEVUELTA, 4)
    anotar(problema, Evento.Tipo.CORREGIDA, 12)
    datos = fila(problema)
    assert datos.asignada_en == momento(3)
    assert datos.entro_en == momento(12)
    # La devolución fue antes de corregirla: la revisión de lo nuevo no está entregada.
    assert datos.revisada_en is None
    assert datos.atrasada is False


@pytest.mark.parametrize(
    "tipo",
    [Evento.Tipo.APROBADA, Evento.Tipo.DEVUELTA, Evento.Tipo.RECHAZADA, Evento.Tipo.FUSIONADA],
)
def test_cada_decision_cuenta_como_revision_entregada(tipo: Evento.Tipo) -> None:
    problema = enviada_el(1)
    anotar(problema, tipo, 5)
    anotar(problema, Evento.Tipo.SEGUIMIENTO, 9)
    anotar(problema, Evento.Tipo.ASIGNADA, 10)
    assert fila(problema).revisada_en == momento(5)


def test_una_decision_en_el_mismo_instante_que_la_correccion_cuenta_como_entregada() -> None:
    problema = enviada_el(1)
    anotar(problema, Evento.Tipo.CORREGIDA, 5)
    anotar(problema, Evento.Tipo.DEVUELTA, 5)
    assert fila(problema).revisada_en == momento(5)


def test_las_fechas_de_un_problema_no_se_mezclan_con_las_de_otro() -> None:
    problema = enviada_el(1)
    otro = crear_problema(crear_autor("otra@ejemplo.cu"))
    anotar(otro, Evento.Tipo.ASIGNADA, 3)
    anotar(otro, Evento.Tipo.CORREGIDA, 4)
    anotar(otro, Evento.Tipo.APROBADA, 5)
    datos = fila(problema)
    assert (datos.entro_en, datos.asignada_en, datos.revisada_en) == (momento(1), None, None)


def test_el_historial_va_en_orden_y_solo_el_de_ese_problema() -> None:
    problema = enviada_el(1)
    anotar(problema, Evento.Tipo.APROBADA, 5)
    anotar(problema, Evento.Tipo.ASIGNADA, 2)
    anotar(crear_problema(crear_autor("otra@ejemplo.cu")), Evento.Tipo.ASIGNADA, 3)
    assert [evento.tipo for evento in historial_de(problema)] == ["asignada", "aprobada"]
