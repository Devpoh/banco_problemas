"""La migración 0006 convierte cada problema con nivel en un problema de una parte."""

from collections.abc import Iterator

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

ANTES = [("problemas", "0005_asignar_publicados")]
DESPUES = [("problemas", "0006_partes")]

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def restaurar_esquema() -> Iterator[None]:
    """Esta prueba mueve el esquema: al terminar lo deja en su última versión para las demás."""
    yield
    ejecutor = MigrationExecutor(connection)
    ejecutor.migrate(ejecutor.loader.graph.leaf_nodes())


def _migrar(destino: list[tuple[str, str]]) -> MigrationExecutor:
    ejecutor = MigrationExecutor(connection)
    ejecutor.migrate(destino)
    return MigrationExecutor(connection)


def _crear(apps, nombre: str, **campos):  # type: ignore[no-untyped-def]
    return apps.get_model("problemas", nombre).objects.create(**campos)


def test_cada_problema_con_nivel_queda_con_una_parte_y_su_estado(restaurar_esquema: None) -> None:
    ejecutor = _migrar(ANTES)
    apps = ejecutor.loader.project_state(ANTES).apps
    institucion = apps.get_model("cuentas", "Institucion").objects.create(
        nombre="Universidad de Ñames", siglas="UÑ"
    )
    autor = apps.get_model("cuentas", "Usuario").objects.create(
        email="ana@ejemplo.cu", institucion=institucion
    )
    base = {
        "descripcion": "Descripción",
        "justificacion": "Impacto",
        "palabras_clave": "datos",
        "entidad_beneficiaria": "UCI",
        "institucion": institucion,
        "autor": autor,
    }
    casos = {
        "sin nivel": {"estado": "pendiente", "nivel": ""},
        "libre": {"estado": "disponible", "nivel": "pregrado"},
        "en curso": {"estado": "en_desarrollo", "nivel": "maestria"},
        "resuelta": {"estado": "resuelto", "nivel": "doctorado"},
        "devuelta": {"estado": "devuelta", "nivel": "pregrado", "motivo": "Falta contexto"},
    }
    for titulo, campos in casos.items():
        _crear(apps, "Problema", titulo=titulo, **base, **campos)

    ejecutor.migrate(DESPUES)
    despues = MigrationExecutor(connection).loader.project_state(DESPUES).apps
    partes = {
        parte.titulo: (parte.nivel, parte.estado, parte.descripcion)
        for parte in despues.get_model("problemas", "Parte").objects.all()
    }

    assert partes == {
        "libre": ("pregrado", "libre", "Descripción"),
        "en curso": ("maestria", "en_desarrollo", "Descripción"),
        "resuelta": ("doctorado", "resuelta", "Descripción"),
        "devuelta": ("pregrado", "libre", "Descripción"),
    }


QUITAR_NIVEL = [("problemas", "0007_quitar_nivel_del_problema")]


def _problema_base(apps, institucion, autor, **campos):  # type: ignore[no-untyped-def]
    datos = {
        "descripcion": "Descripción",
        "justificacion": "Impacto",
        "palabras_clave": "datos",
        "entidad_beneficiaria": "UCI",
        "institucion": institucion,
        "autor": autor,
        **campos,
    }
    return _crear(apps, "Problema", **datos)


def _institucion_y_autor(apps):  # type: ignore[no-untyped-def]
    institucion = apps.get_model("cuentas", "Institucion").objects.create(
        nombre="Universidad de Ñames", siglas="UÑ"
    )
    autor = apps.get_model("cuentas", "Usuario").objects.create(
        email="ana@ejemplo.cu", institucion=institucion
    )
    return institucion, autor


def test_la_0007_quita_el_nivel_del_problema_y_conserva_las_partes(
    restaurar_esquema: None,
) -> None:
    ejecutor = _migrar(DESPUES)
    apps = ejecutor.loader.project_state(DESPUES).apps
    institucion, autor = _institucion_y_autor(apps)
    problema = _problema_base(
        apps, institucion, autor, titulo="Publicado", estado="disponible", nivel="pregrado"
    )
    _crear(apps, "Parte", problema=problema, titulo="Su parte", nivel="pregrado")

    ejecutor.migrate(QUITAR_NIVEL)
    despues = MigrationExecutor(connection).loader.project_state(QUITAR_NIVEL).apps
    modelo = despues.get_model("problemas", "Problema")

    assert "nivel" not in {campo.name for campo in modelo._meta.get_fields()}
    assert [(p.titulo, p.nivel) for p in despues.get_model("problemas", "Parte").objects.all()] == [
        ("Su parte", "pregrado")
    ]


def test_deshacer_la_0007_devuelve_al_problema_el_nivel_de_su_primera_parte(
    restaurar_esquema: None,
) -> None:
    ejecutor = _migrar(QUITAR_NIVEL)
    apps = ejecutor.loader.project_state(QUITAR_NIVEL).apps
    institucion, autor = _institucion_y_autor(apps)
    # Publicado antes de que existiera `nivel` en el esquema: el reverse no puede dejarlo vacío.
    publicado = _problema_base(apps, institucion, autor, titulo="Publicado", estado="disponible")
    _crear(apps, "Parte", problema=publicado, titulo="Primera", nivel="doctorado")
    _crear(apps, "Parte", problema=publicado, titulo="Segunda", nivel="pregrado")
    sin_nivel = _problema_base(apps, institucion, autor, titulo="Sin nivel", estado="pendiente")
    _crear(apps, "Parte", problema=sin_nivel, titulo="Sugerida", nivel="")
    sin_partes = _problema_base(apps, institucion, autor, titulo="Sin partes", estado="pendiente")

    ejecutor.migrate(DESPUES)
    antes = MigrationExecutor(connection).loader.project_state(DESPUES).apps
    niveles = {p.titulo: p.nivel for p in antes.get_model("problemas", "Problema").objects.all()}

    assert niveles == {"Publicado": "doctorado", "Sin nivel": "", "Sin partes": ""}
    assert sin_partes.pk
