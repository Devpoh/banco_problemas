"""El nivel ya vive en las partes: se quita del problema.

Al deshacer, el problema recupera el nivel de su primera parte (el de las demás se pierde).
"""

from typing import Any

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

NIVELES = ["pregrado", "maestria", "doctorado"]


def restaurar_nivel(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    # `Any`: al deshacer, el modelo histórico tiene `nivel` y el actual no.
    problema: Any = apps.get_model("problemas", "Problema")
    parte = apps.get_model("problemas", "Parte")
    primeras: dict[int, str] = {}
    for fila in parte.objects.exclude(nivel="").order_by("id").values("problema_id", "nivel"):
        primeras.setdefault(fila["problema_id"], fila["nivel"])
    for nivel in NIVELES:
        problema.objects.filter(pk__in=[pk for pk, n in primeras.items() if n == nivel]).update(
            nivel=nivel
        )


class Migration(migrations.Migration):
    dependencies = [("problemas", "0006_partes")]

    # Al deshacer, Django recorre esto de atrás hacia delante: primero vuelve el campo, luego
    # `problema_nivel_valido`, después se restaura el nivel y solo al final vuelve la regla que
    # exige nivel a lo público (con el nivel aún vacío fallaría).
    operations = [
        migrations.RemoveConstraint(model_name="problema", name="problema_publico_con_nivel"),
        migrations.RunPython(migrations.RunPython.noop, restaurar_nivel),
        migrations.RemoveConstraint(model_name="problema", name="problema_nivel_valido"),
        migrations.RemoveField(model_name="problema", name="nivel"),
    ]
