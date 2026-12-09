"""Un icono mal escrito no da error: simplemente no se ve. Este test lo convierte en rojo."""

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SPRITE = RAIZ / "static" / "img" / "iconos.svg"
PLANTILLAS = RAIZ / "templates"
USO = re.compile(r'_icono\.html" with nombre="([a-z0-9-]+)"')


def iconos_del_sprite() -> set[str]:
    return set(re.findall(r'<symbol id="([a-z0-9-]+)"', SPRITE.read_text(encoding="utf-8")))


def iconos_usados() -> dict[str, set[str]]:
    usados: dict[str, set[str]] = {}
    for plantilla in PLANTILLAS.rglob("*.html"):
        for nombre in USO.findall(plantilla.read_text(encoding="utf-8")):
            usados.setdefault(nombre, set()).add(plantilla.name)
    return usados


def test_el_sprite_tiene_iconos() -> None:
    assert len(iconos_del_sprite()) > 20


def test_las_plantillas_usan_iconos() -> None:
    assert len(iconos_usados()) > 20


def test_todo_icono_usado_existe_en_el_sprite() -> None:
    faltan = {
        nombre: sorted(plantillas)
        for nombre, plantillas in iconos_usados().items()
        if nombre not in iconos_del_sprite()
    }
    assert faltan == {}, (
        f"Iconos que no están en el sprite (añádelos a scripts/iconos.mjs): {faltan}"
    )
