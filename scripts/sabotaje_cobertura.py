"""Cobertura por test para el sabotaje dirigido.

Se corren los tests del módulo una vez con `--cov-context=test` y se lee qué tests pasan por cada
línea. Así cada sabotaje corre solo los tests que pueden detectarlo, y una línea que ningún test
ejecuta es un sabotaje vivo al instante, sin lanzar nada. El contexto vacío ('') significa "se
ejecutó al importar": esas líneas usan todos los tests del módulo (no se puede acotar).
"""

import subprocess
from pathlib import Path

from coverage import CoverageData

IMPORTACION = ""  # contexto de lo que corre al importar, fuera de cualquier test


def medir(
    python: str, copia: Path, tests_rel: list[str], entorno: dict[str, str], paquete: str = "banco"
) -> dict[str, dict[int, set[str]]] | None:
    """{archivo relativo: {línea: {ids de test}}} o None si los tests fallan sin sabotaje."""
    datos = copia / ".cobertura-sabotaje"
    datos.unlink(missing_ok=True)
    orden = [
        python, "-m", "pytest", *tests_rel, "-x", "-q", "-p", "no:cacheprovider",
        f"--basetemp={copia / '.pytest-tmp'}", f"--cov={paquete}", "--cov-context=test",
        "--cov-report=",
    ]  # fmt: skip
    try:
        resultado = subprocess.run(
            orden, cwd=copia, env={**entorno, "COVERAGE_FILE": str(datos)},
            capture_output=True, timeout=300,
        )  # fmt: skip
    except subprocess.TimeoutExpired:
        return None
    if resultado.returncode != 0 or not datos.exists():
        return None
    return leer(datos, copia)


def leer(datos: Path, copia: Path) -> dict[str, dict[int, set[str]]]:
    lector = CoverageData(basename=str(datos))
    lector.read()
    resultado: dict[str, dict[int, set[str]]] = {}
    for archivo in lector.measured_files():
        try:
            rel = Path(archivo).resolve().relative_to(copia.resolve()).as_posix()
        except ValueError:
            continue  # fuera de la copia
        resultado[rel] = {
            linea: {contexto.partition("|")[0] for contexto in contextos}
            for linea, contextos in lector.contexts_by_lineno(archivo).items()
        }
    return resultado


def tests_para(
    cobertura: dict[int, set[str]], inicio: int, fin: int, archivos_de_test: list[str]
) -> list[str] | None:
    """Ids de test (solo de `archivos_de_test`) que ejecutan algo entre `inicio` y `fin`.

    - `[]`: ningún test ejecuta esas líneas (sabotaje vivo al instante).
    - `None`: corre al importar; no se puede acotar y se usan todos los tests del módulo."""
    contextos: set[str] = set()
    for linea in range(inicio, fin + 1):
        contextos |= cobertura.get(linea, set())
    if IMPORTACION in contextos:
        return None
    return sorted(c for c in contextos if c.partition("::")[0] in archivos_de_test)
