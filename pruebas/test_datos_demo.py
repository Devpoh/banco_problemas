"""Los datos de ejemplo cargan: si fallan, `INICIAR.bat` abre un portal vacío sin avisar."""

from pathlib import Path

import pytest
from django.core.management import call_command

from banco.cuentas.models import Usuario
from banco.problemas.consultas_reparto import sin_asignar
from banco.problemas.flujo import ESTADOS_PUBLICOS, estado_por_partes
from banco.problemas.models import Parte, Problema, Solicitud
from banco.problemas.permisos import puede_recibir

pytestmark = pytest.mark.django_db
DEMO = Path(__file__).resolve().parent.parent / "datos_demo" / "demo.json"


def test_los_datos_de_ejemplo_permiten_probar_el_reparto() -> None:
    call_command("loaddata", str(DEMO), verbosity=0)
    investigador = Usuario.objects.get(email="investigador@example.com")
    assert Problema.objects.filter(estado="pendiente", asignado=investigador).exists()
    assert sin_asignar().exists()


def test_los_datos_de_ejemplo_permiten_probar_las_partes_y_las_tesis() -> None:
    call_command("loaddata", str(DEMO), verbosity=0)
    assert any(len(problema.niveles) >= 2 for problema in Problema.objects.all())
    assert Solicitud.objects.filter(
        estado="pendiente", parte__problema__asignado__email="investigador@example.com"
    ).exists()
    constancias = Parte.objects.filter(estado="resuelta", anio_resuelta__isnull=False)
    assert constancias.filter(solicitudes__estado="aceptada").exists()
    assert constancias.filter(solicitudes__isnull=True).exists()
    assert any(parte.enlace for parte in constancias)
    assert any(not parte.enlace for parte in constancias)


def test_los_datos_de_ejemplo_no_contradicen_el_estado_automatico() -> None:
    """`loaddata` no recalcula nada: lo escrito a mano tiene que salir ya coherente."""
    call_command("loaddata", str(DEMO), verbosity=0)
    publicados = Problema.objects.filter(estado__in=ESTADOS_PUBLICOS).prefetch_related("partes")
    assert publicados
    descuadrados = [
        problema.pk
        for problema in publicados
        if estado_por_partes(parte.estado for parte in problema.partes.all()) != problema.estado
    ]
    assert descuadrados == []
    assert not Solicitud.objects.filter(estado="aceptada", parte__estado="libre").exists()


def test_ningun_dato_de_ejemplo_asigna_a_quien_no_puede_revisar() -> None:
    call_command("loaddata", str(DEMO), verbosity=0)
    asignados = Problema.objects.filter(asignado__isnull=False).select_related("asignado")
    assert asignados.exists()
    assert [p.pk for p in asignados if not puede_recibir(p.asignado, p)] == []
