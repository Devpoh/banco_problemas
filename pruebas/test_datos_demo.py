"""Los datos de ejemplo cargan: si fallan, `INICIAR.bat` abre un portal vacío sin avisar."""

from pathlib import Path

import pytest
from django.core.management import call_command

from banco.cuentas.models import Usuario
from banco.problemas.consultas_reparto import sin_asignar
from banco.problemas.models import Problema
from banco.problemas.permisos import puede_recibir

pytestmark = pytest.mark.django_db
DEMO = Path(__file__).resolve().parent.parent / "datos_demo" / "demo.json"


def test_los_datos_de_ejemplo_permiten_probar_el_reparto() -> None:
    call_command("loaddata", str(DEMO), verbosity=0)
    investigador = Usuario.objects.get(email="investigador@example.com")
    assert Problema.objects.filter(estado="pendiente", asignado=investigador).exists()
    assert sin_asignar().exists()


def test_ningun_dato_de_ejemplo_asigna_a_quien_no_puede_revisar() -> None:
    call_command("loaddata", str(DEMO), verbosity=0)
    asignados = Problema.objects.filter(asignado__isnull=False).select_related("asignado")
    assert asignados.exists()
    assert [p.pk for p in asignados if not puede_recibir(p.asignado, p)] == []
