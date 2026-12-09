from django.contrib.postgres.operations import UnaccentExtension
from django.db import migrations


class Migration(migrations.Migration):
    """La búsqueda del catálogo no distingue tildes («informatica» encuentra «informática»)."""

    dependencies = [("problemas", "0002_indice_estado_creado")]

    operations = [UnaccentExtension()]
