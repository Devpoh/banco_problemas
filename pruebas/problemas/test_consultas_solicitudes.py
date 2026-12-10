"""Lecturas de las solicitudes de tesis: lo por decidir, lo de cada persona y lo público."""

from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from banco.problemas.consultas import (
    BANDEJA_INICIAL,
    BANDEJA_SIN_ASIGNAR,
    BANDEJA_SOLICITUDES,
    bandejas_de,
    cola_de,
    tareas_de,
)
from banco.problemas.consultas_solicitudes import (
    ATRIBUTO_TESIS,
    con_solicitudes_por_decidir,
    numero_por_decidir,
    partes_con_solicitudes,
    partes_con_tesis,
    solicitudes_de,
)
from banco.problemas.flujo import EstadoSolicitud
from banco.problemas.models import Problema
from pruebas.problemas.ayudas import (
    asignado_en_estado,
    crear_admin,
    crear_autor,
    crear_institucion,
    crear_investigador,
    crear_parte,
    crear_solicitud,
    crear_tesista,
)

pytestmark = pytest.mark.django_db
ACEPTADA = EstadoSolicitud.ACEPTADA.value
RECHAZADA = EstadoSolicitud.RECHAZADA.value


def publicado(correo: str = "ana@ejemplo.cu") -> Problema:
    return asignado_en_estado(crear_autor(correo), "disponible")


def test_por_decidir_cuenta_solo_las_pendientes_de_todas_las_partes_sin_inflarse() -> None:
    problema = publicado()
    primera = problema.partes.get()
    segunda = crear_parte(problema, titulo="Segunda")
    crear_solicitud(primera, crear_tesista("a@ejemplo.cu"))
    crear_solicitud(primera, crear_tesista("b@ejemplo.cu"))
    crear_solicitud(segunda, crear_tesista("c@ejemplo.cu"))
    crear_solicitud(segunda, crear_tesista("d@ejemplo.cu"), estado=RECHAZADA)
    encontrados = list(con_solicitudes_por_decidir(Problema.objects.all()))
    assert [(p.pk, p.por_decidir) for p in encontrados] == [(problema.pk, 3)]
    assert numero_por_decidir(Problema.objects.all()) == 3


def test_por_decidir_ignora_lo_ya_decidido_y_lo_que_no_tiene_solicitudes() -> None:
    decidido = publicado("uno@ejemplo.cu")
    crear_solicitud(decidido.partes.get(), crear_tesista(), estado=ACEPTADA)
    publicado("dos@ejemplo.cu")
    assert list(con_solicitudes_por_decidir(Problema.objects.all())) == []
    assert numero_por_decidir(Problema.objects.all()) == 0


def test_numero_por_decidir_solo_cuenta_los_problemas_pedidos() -> None:
    uno = publicado("uno@ejemplo.cu")
    otro = publicado("dos@ejemplo.cu")
    crear_solicitud(uno.partes.get(), crear_tesista("a@ejemplo.cu"))
    crear_solicitud(otro.partes.get(), crear_tesista("b@ejemplo.cu"))
    assert numero_por_decidir(Problema.objects.filter(pk=uno.pk)) == 1


def test_las_partes_con_solicitudes_son_solo_las_del_problema_y_llegan_precargadas() -> None:
    problema = publicado("uno@ejemplo.cu")
    crear_parte(problema, titulo="Segunda")
    otro = publicado("dos@ejemplo.cu")
    crear_solicitud(problema.partes.first(), crear_tesista("a@ejemplo.cu"))
    crear_solicitud(otro.partes.get(), crear_tesista("b@ejemplo.cu"))
    partes = list(partes_con_solicitudes(problema))
    assert {p.problema_id for p in partes} == {problema.pk}
    assert len(partes) == 2
    with CaptureQueriesContext(connection) as consultas:
        total = sum(len(p.solicitudes.all()) for p in partes)
        nombres = [s.solicitante.email for p in partes for s in p.solicitudes.all()]
    assert (total, nombres, len(consultas)) == (1, ["a@ejemplo.cu"], 0)


def test_las_solicitudes_de_una_parte_salen_de_la_mas_antigua_a_la_mas_nueva() -> None:
    parte = publicado().partes.get()
    ahora = timezone.now()
    nuevas = crear_solicitud(parte, crear_tesista("a@ejemplo.cu"), creado=ahora)
    viejas = crear_solicitud(parte, crear_tesista("b@ejemplo.cu"), creado=ahora - timedelta(days=2))
    [leida] = partes_con_solicitudes(parte.problema)
    assert [s.pk for s in leida.solicitudes.all()] == [viejas.pk, nuevas.pk]


def test_las_solicitudes_de_una_persona_son_solo_suyas_y_la_mas_reciente_primero() -> None:
    parte = publicado().partes.get()
    yo = crear_tesista("yo@ejemplo.cu")
    ahora = timezone.now()
    vieja = crear_solicitud(parte, yo, estado=RECHAZADA, creado=ahora - timedelta(days=3))
    nueva = crear_solicitud(parte, yo, creado=ahora)
    crear_solicitud(parte, crear_tesista("otra@ejemplo.cu"))
    propias = list(solicitudes_de(yo))
    assert [s.pk for s in propias] == [nueva.pk, vieja.pk]
    with CaptureQueriesContext(connection) as consultas:
        [(s.parte.titulo, s.parte.problema.titulo) for s in propias]
    assert len(consultas) == 0


def test_sin_solicitudes_una_persona_no_ve_nada() -> None:
    assert list(solicitudes_de(crear_tesista())) == []


def test_las_partes_publicas_solo_traen_la_tesis_aceptada_con_su_solicitante() -> None:
    problema = publicado()
    parte = problema.partes.get()
    libre = crear_parte(problema, titulo="Libre")
    crear_solicitud(parte, crear_tesista("a@ejemplo.cu"), titulo_tesis="Pedida")
    crear_solicitud(
        parte, crear_tesista("b@ejemplo.cu"), titulo_tesis="Rechazada", estado=RECHAZADA
    )
    aceptada = crear_solicitud(
        parte, crear_tesista("c@ejemplo.cu", first_name="Carla"), estado=ACEPTADA
    )
    leidas = {p.pk: p for p in partes_con_tesis().filter(problema=problema)}
    assert [s.pk for s in getattr(leidas[parte.pk], ATRIBUTO_TESIS)] == [aceptada.pk]
    assert getattr(leidas[libre.pk], ATRIBUTO_TESIS) == []
    with CaptureQueriesContext(connection) as consultas:
        nombre = str(getattr(leidas[parte.pk], ATRIBUTO_TESIS)[0].solicitante)
    assert (nombre, len(consultas)) == ("Carla", 0)


# --- bandeja y campana ---


def test_la_bandeja_de_solicitudes_es_de_quien_revisa_y_no_de_los_demas() -> None:
    assert BANDEJA_SOLICITUDES in bandejas_de(crear_admin())
    assert BANDEJA_SOLICITUDES in bandejas_de(crear_investigador())


def test_la_cola_de_solicitudes_solo_trae_los_problemas_con_algo_por_decidir() -> None:
    con = publicado("uno@ejemplo.cu")
    sin = publicado("dos@ejemplo.cu")
    crear_solicitud(con.partes.get(), crear_tesista("a@ejemplo.cu"))
    crear_solicitud(sin.partes.get(), crear_tesista("b@ejemplo.cu"), estado=RECHAZADA)
    cola = list(cola_de(crear_admin(), BANDEJA_SOLICITUDES))
    assert [(p.pk, p.por_decidir) for p in cola] == [(con.pk, 1)]


def test_la_cola_de_solicitudes_no_trae_lo_que_no_esta_publicado() -> None:
    # Los servicios no lo permiten; si un dato así llega a la base, la bandeja enlazaría a un 404.
    pendiente = asignado_en_estado(crear_autor(), "pendiente")
    crear_solicitud(crear_parte(pendiente), crear_tesista("a@ejemplo.cu"))
    assert list(cola_de(crear_admin(), BANDEJA_SOLICITUDES)) == []


def test_la_cola_de_solicitudes_del_investigador_es_solo_lo_que_le_asignaron() -> None:
    mio = publicado("uno@ejemplo.cu")
    ajeno = asignado_en_estado(
        crear_autor("dos@ejemplo.cu"), "disponible", institucion=crear_institucion("Otra")
    )
    crear_solicitud(mio.partes.get(), crear_tesista("a@ejemplo.cu"))
    crear_solicitud(ajeno.partes.get(), crear_tesista("b@ejemplo.cu"))
    cola = list(cola_de(mio.asignado, BANDEJA_SOLICITUDES))
    assert [p.pk for p in cola] == [mio.pk]


def test_la_campana_suma_las_solicitudes_por_decidir_tras_lo_demas() -> None:
    problema = publicado()
    parte = problema.partes.get()
    crear_solicitud(parte, crear_tesista("a@ejemplo.cu"))
    crear_solicitud(parte, crear_tesista("b@ejemplo.cu"))
    assert tareas_de(problema.asignado) == [(BANDEJA_SOLICITUDES, 2)]
    assert tareas_de(crear_admin()) == [(BANDEJA_SOLICITUDES, 2)]
    assert (BANDEJA_SIN_ASIGNAR, 0) not in tareas_de(crear_admin())
    assert BANDEJA_INICIAL not in dict(tareas_de(problema.asignado))
    assert tareas_de(crear_tesista("c@ejemplo.cu")) == []
