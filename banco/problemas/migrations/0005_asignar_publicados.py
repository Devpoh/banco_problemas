"""Lo ya publicado queda a cargo de quien lo aprobó, para que no pierda el acceso con el reparto.

Solo si esa persona aún puede revisarlo: admin, o investigador de la institución del problema.
"""

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor
from django.db.models import F, Q

ESTADOS_PUBLICOS = ("disponible", "en_desarrollo", "resuelto")


def asignar(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    problema = apps.get_model("problemas", "Problema")
    puede = Q(responsable__rol="admin") | Q(
        responsable__rol="investigador", responsable__institucion=F("institucion")
    )
    candidatos = problema.objects.filter(
        puede, estado__in=ESTADOS_PUBLICOS, responsable__is_active=True
    ).values_list("pk", "responsable")
    for pk, responsable in list(candidatos):
        problema.objects.filter(pk=pk).update(asignado=responsable)


def deshacer(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    apps.get_model("problemas", "Problema").objects.filter(estado__in=ESTADOS_PUBLICOS).update(
        asignado=None
    )


class Migration(migrations.Migration):
    dependencies = [("problemas", "0004_asignado_y_eventos")]
    operations = [migrations.RunPython(asignar, deshacer)]
