"""Crea las partes y convierte cada problema con nivel en un problema de una parte.

La parte hereda el título, la descripción, el nivel y el estado que tenía el problema. Los problemas
sin nivel (propuestas aún sin clasificar) no tienen parte: la crea quien revisa.
"""

from typing import Any

import django.db.models.deletion
from django.apps.registry import Apps
from django.db import migrations, models
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

# Lo que no está aquí (pendiente, devuelta…) todavía no se trabaja: su parte nace libre.
ESTADO_DE_LA_PARTE = {"en_desarrollo": "en_desarrollo", "resuelto": "resuelta"}
ESTADO_LIBRE = "libre"
LOTE = 500


def copiar_niveles(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    # `Any`: el modelo histórico aún tiene `nivel`, que el modelo actual ya no tiene.
    problema: Any = apps.get_model("problemas", "Problema")
    parte = apps.get_model("problemas", "Parte")
    con_nivel = problema.objects.exclude(nivel="").order_by("pk")
    parte.objects.bulk_create(
        (
            parte(
                problema=origen,
                titulo=origen.titulo,
                descripcion=origen.descripcion,
                nivel=origen.nivel,
                estado=ESTADO_DE_LA_PARTE.get(origen.estado, ESTADO_LIBRE),
            )
            for origen in con_nivel.iterator(chunk_size=LOTE)
        ),
        batch_size=LOTE,
    )


class Migration(migrations.Migration):
    dependencies = [("problemas", "0005_asignar_publicados")]

    operations = [
        migrations.CreateModel(
            name="Parte",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("titulo", models.CharField(max_length=250, verbose_name="título")),
                ("descripcion", models.TextField(blank=True, verbose_name="descripción")),
                (
                    "nivel",
                    models.CharField(
                        blank=True,
                        choices=[
                            ("pregrado", "Pregrado"),
                            ("maestria", "Maestría"),
                            ("doctorado", "Doctorado"),
                        ],
                        max_length=20,
                    ),
                ),
                (
                    "estado",
                    models.CharField(
                        choices=[
                            ("libre", "Libre"),
                            ("en_desarrollo", "En desarrollo"),
                            ("resuelta", "Resuelta"),
                        ],
                        default="libre",
                        editable=False,
                        max_length=20,
                    ),
                ),
                (
                    "problema",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="partes",
                        to="problemas.problema",
                    ),
                ),
            ],
            options={
                "ordering": ["id"],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("estado__in", ["libre", "en_desarrollo", "resuelta"])),
                        name="parte_estado_valido",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("nivel", ""),
                            ("nivel__in", ["pregrado", "maestria", "doctorado"]),
                            _connector="OR",
                        ),
                        name="parte_nivel_valido",
                    ),
                ],
            },
        ),
        # Deshacer no borra nada: `nivel` sigue en el problema y la tabla se elimina sola.
        migrations.RunPython(copiar_niveles, migrations.RunPython.noop),
    ]
