#!/usr/bin/env python
"""Autosabotaje del Banco de problemas (pruebas de mutación por AST): rompe la lógica una cosa
cada vez y comprueba que su test falla. Un sabotaje que sobrevive es un test que falta.

Siempre trabaja en copias de `banco/` y `pruebas/` en `.temporal/sabotaje/`: el repo no se toca.
Uso: python scripts/sabotaje.py [parte …] [--cambiados | --desde <ref>] [--contar] [--sin-huella]
                                [--metodo dirigido|clasico] [--hilos N]
- `dirigido` (por defecto): cada sabotaje corre solo los tests que pasan por su línea, y una línea
  que ningún test ejecuta es un vivo al instante. `clasico` = el método clásico (todos los
  tests del módulo en cada sabotaje); queda para la prueba A/B del laboratorio.
- `--hilos N`: N copias en paralelo (3 caben en 7 GB con tests puros).
- Huella: un módulo con 0 vivos se salta mientras ni él, ni sus tests, ni estos scripts cambien.
Sale con 1 si algo sobrevive y con 2 si los tests ya fallan sin sabotaje (andamio roto).
"""

import argparse
import hashlib
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import sabotaje_cobertura as cobertura
import sabotaje_motor as motor

RAIZ = Path(__file__).resolve().parents[1]
TIEMPO_MAXIMO = 60  # un sabotaje puede dejar un bucle infinito: cortado cuenta como detectado
# Solo módulos con lógica: vistas finas, admin, modelos declarativos y settings no se sabotean.
# Por el comienzo del nombre: con una lista a mano, un módulo nuevo se saltaba y salía «0 vivos».
SABOTEABLES = {
    "flujo",
    "permisos",
    "validadores",
    "servicios",
    "consultas",
    "formularios",
    "correos",
}
SE_COPIA = ("banco", "config", "pruebas", "templates")
NO_SE_COPIA = shutil.ignore_patterns("__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache")
FALLO = re.compile(r"^FAILED (\S+)", re.MULTILINE)


class AndamioRoto(Exception):
    """Los tests ya fallan sin sabotaje: los "detectados" mentirían."""


def tests_de(modulo: Path, raiz: Path) -> list[Path]:
    """Tests propios de un módulo: `pruebas/<pieza>/test_<nombre>.py` o `pruebas/test_<nombre>.py`."""  # noqa: E501
    nombre = f"test_{modulo.stem}.py"
    candidatos = [raiz / "pruebas" / modulo.parent.name / nombre, raiz / "pruebas" / nombre]
    return [c for c in candidatos if c.is_file()]


def objetivos(raiz: Path) -> list[tuple[Path, list[Path]]]:
    """Módulos saboteables de `banco/` con su test, en orden estable."""
    lista = []
    for modulo in sorted((raiz / "banco").rglob("*.py")):
        if "__pycache__" in modulo.parts or modulo.stem.split("_")[0] not in SABOTEABLES:
            continue
        if tests := tests_de(modulo, raiz):
            lista.append((modulo, tests))
    return lista


def rel(ruta: Path, raiz: Path) -> str:
    return ruta.relative_to(raiz).as_posix()


def filtrar(lista, raiz: Path, partes: list[str], cambiados: set[str] | None):
    elegidos = []
    for modulo, tests in lista:
        if partes and not any(p in rel(modulo, raiz) for p in partes):
            continue
        if (
            cambiados is not None
            and not {rel(modulo, raiz), *(rel(t, raiz) for t in tests)} & cambiados
        ):
            continue
        elegidos.append((modulo, tests))
    return elegidos


def archivos_cambiados(raiz: Path, ref: str | None) -> set[str]:
    """Cambiados respecto a `ref` (o sin commit si no hay), más los nuevos sin seguimiento."""

    def git(*args: str) -> list[str]:
        salida = subprocess.run(
            ["git", *args], cwd=raiz, capture_output=True, text=True, check=True
        )
        return [linea for linea in salida.stdout.splitlines() if linea]

    return {
        *git("diff", "--name-only", ref or "HEAD"),
        *git("ls-files", "--others", "--exclude-standard"),
    }


def python_del_venv(raiz: Path) -> str:
    for candidato in (raiz / ".venv" / "Scripts" / "python.exe", raiz / ".venv" / "bin" / "python"):
        if candidato.is_file():
            return str(candidato)
    return sys.executable


def correr(
    python: str, copia: Path, objetivos_pytest: list[str], entorno
) -> tuple[bool, list[str]]:
    """(pasan, ids que fallaron). Un tiempo agotado cuenta como fallo."""
    orden = [
        python, "-m", "pytest", *objetivos_pytest, "-x", "-q", "-rf", "-p", "no:cacheprovider",
        f"--basetemp={copia / '.pytest-tmp'}",
    ]  # fmt: skip
    # Una base por copia: compartida, dos pytest chocan y el choque cuenta como «detectado».
    entorno = {**entorno, "POSTGRES_DB": f"banco_{copia.name.replace('-', '_')}"}
    try:
        r = subprocess.run(
            orden, cwd=copia, env=entorno, capture_output=True, timeout=TIEMPO_MAXIMO
        )
    except subprocess.TimeoutExpired:
        return False, []
    return r.returncode == 0, FALLO.findall(r.stdout.decode("utf-8", "replace"))


def huella(*contenidos: str) -> str:
    suma = hashlib.sha256()
    for contenido in contenidos:
        suma.update(contenido.encode("utf-8"))
        suma.update(b"\0")
    return suma.hexdigest()


def huella_de(modulo: Path, tests: list[Path], version: str) -> str:
    return huella(
        version,
        modulo.read_text(encoding="utf-8"),
        *(t.read_text(encoding="utf-8") for t in sorted(tests)),
    )


def leer_huellas(ruta: Path) -> dict[str, str]:
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def crear_copias(raiz: Path, base: Path, cuantas: int) -> list[Path]:
    """Una copia por hilo. Sin ignorar errores: una copia vieja a medias falsearía el resultado."""
    if base.exists():
        shutil.rmtree(base)
    copias = []
    for i in range(cuantas):
        copia = base / f"copia-{i}"
        copia.mkdir(parents=True)
        for carpeta in SE_COPIA:
            if (raiz / carpeta).is_dir():
                shutil.copytree(raiz / carpeta, copia / carpeta, ignore=NO_SE_COPIA)
        shutil.copy2(raiz / "pyproject.toml", copia / "pyproject.toml")
        copias.append(copia)
    return copias


def planear(
    codigo: str, metodo: str, mapa_cobertura, tests_ids: list[str], archivos_test: list[str]
):
    """[(índice, línea, nombre, tests)] por sabotaje; `tests` = None → vivo al instante."""
    trabajos = []
    for indice, linea, nombre in motor.sabotajes_de(codigo):
        tests = tests_ids
        if metodo == "dirigido" and mapa_cobertura is not None:
            inicio, fin = motor.sentencia_de(codigo, linea)
            acotados = cobertura.tests_para(mapa_cobertura, inicio, fin, archivos_test)
            tests = tests_ids if acotados is None else acotados
        trabajos.append((indice, linea, nombre, tests))
    return trabajos


def sabotear_modulo(modulo, tests, *, raiz, copias, python, entorno, metodo, informar):
    """Devuelve (detectados, vivos, vivos_en_este_modulo)."""
    principal = copias[0]
    destino_rel = rel(modulo, raiz)
    archivos_test = [rel(t, raiz) for t in tests]
    original = modulo.read_text(encoding="utf-8")
    mapa = None
    if metodo == "dirigido":
        medido = cobertura.medir(python, principal, archivos_test, entorno)
        if medido is None:
            raise AndamioRoto(f"{destino_rel}: sus tests fallan sin sabotaje")
        mapa = medido.get(destino_rel, {})
    elif not correr(python, principal, archivos_test, entorno)[0]:
        raise AndamioRoto(f"{destino_rel}: sus tests fallan sin sabotaje")

    lineas = original.splitlines()
    trabajos = planear(original, metodo, mapa, archivos_test, archivos_test)
    libres: queue.Queue[Path] = queue.Queue()
    for copia in copias:
        libres.put(copia)
    asesino: list[str] = []  # el último test que detectó algo, para probarlo primero

    def ejecutar(trabajo):
        indice, linea, nombre, tests_a_correr = trabajo
        if not tests_a_correr:
            return trabajo, False  # ningún test ejecuta esa línea: vivo sin correr nada
        if asesino and asesino[0] in tests_a_correr:
            tests_a_correr = [asesino[0], *(t for t in tests_a_correr if t != asesino[0])]
        copia = libres.get()
        archivo = copia / destino_rel
        try:
            archivo.write_text(motor.aplicar(original, indice), encoding="utf-8")
            pasa, fallidos = correr(python, copia, tests_a_correr, entorno)
        finally:
            archivo.write_text(original, encoding="utf-8")
            libres.put(copia)
        if not pasa and fallidos:
            asesino[:] = [fallidos[0]]
        return trabajo, pasa

    with ThreadPoolExecutor(max_workers=len(copias)) as pool:
        resultados = list(pool.map(ejecutar, trabajos))
    vivos = []
    for (_, linea, nombre, tests_a_correr), pasa in resultados:
        if pasa or not tests_a_correr:
            sufijo = "" if tests_a_correr else " (ningún test ejecuta esa línea)"
            vivos.append(f"{destino_rel}:{linea} — {nombre}{sufijo} — {lineas[linea - 1].strip()}")
    detectados = len(trabajos) - len(vivos)
    informar(f"{destino_rel}: {detectados}/{len(trabajos)} detectados")
    return detectados, vivos


def main(argumentos: list[str] | None = None, raiz: Path = RAIZ) -> int:
    lector = argparse.ArgumentParser(description="Autosabotaje del Banco de problemas.")
    lector.add_argument("partes", nargs="*")
    lector.add_argument("--cambiados", action="store_true")
    lector.add_argument("--desde")
    lector.add_argument("--contar", action="store_true")
    lector.add_argument("--sin-huella", action="store_true")
    lector.add_argument("--metodo", choices=["dirigido", "clasico"], default="dirigido")
    lector.add_argument("--hilos", type=int, default=1)
    opciones = lector.parse_args(argumentos)

    inicio = time.monotonic()
    cambiados = (
        archivos_cambiados(raiz, opciones.desde) if opciones.cambiados or opciones.desde else None
    )
    lista = filtrar(objetivos(raiz), raiz, opciones.partes, cambiados)
    candidatos = len(lista)
    ruta_huellas = raiz / ".temporal" / "huellas-sabotaje.json"
    huellas = leer_huellas(ruta_huellas)
    version = huella(
        *(
            Path(__file__).with_name(n).read_text(encoding="utf-8")
            for n in ("sabotaje.py", "sabotaje_motor.py", "sabotaje_cobertura.py")
        )
    )
    saltados = (
        []
        if opciones.sin_huella
        else [(m, t) for m, t in lista if huellas.get(rel(m, raiz)) == huella_de(m, t, version)]
    )
    lista = [par for par in lista if par not in saltados]
    for modulo, _ in saltados:
        print(f"{rel(modulo, raiz)}: sin cambios desde su último 0 vivos: se salta")
    if opciones.contar:
        total = 0
        for modulo, _ in lista:
            cuantos = len(motor.sabotajes_de(modulo.read_text(encoding="utf-8")))
            total += cuantos
            print(f"{rel(modulo, raiz)}: {cuantos}")
        print(f"RESULTADO: {total} sabotajes posibles")
        return 0
    if cambiados is not None and not candidatos:
        print("Ninguna lógica con test ha cambiado: nada que sabotear.")
    nota = f" ({len(saltados)} saltados por huella)" if saltados else ""
    if not lista:
        print(f"RESULTADO: 0 detectados, 0 vivos{nota}")
        return 0

    copias = crear_copias(raiz, raiz / ".temporal" / "sabotaje", max(1, opciones.hilos))
    entorno = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    python = python_del_venv(raiz)
    detectados, vivos = 0, []
    try:
        for modulo, tests in lista:
            d, v = sabotear_modulo(
                modulo, tests, raiz=raiz, copias=copias, python=python, entorno=entorno,
                metodo=opciones.metodo, informar=print,
            )  # fmt: skip
            detectados += d
            vivos += v
            if not v:
                huellas[rel(modulo, raiz)] = huella_de(modulo, tests, version)
                ruta_huellas.parent.mkdir(parents=True, exist_ok=True)
                ruta_huellas.write_text(json.dumps(huellas, indent=1) + "\n", encoding="utf-8")
    except AndamioRoto as error:
        print(f"ANDAMIO ROTO: {error}. Arregla los tests antes de sabotear.")
        return 2
    segundos = time.monotonic() - inicio
    for vivo in vivos:
        print(f"VIVO: {vivo}")
    print(
        f"RESULTADO: {detectados} detectados, {len(vivos)} vivos{nota} "
        f"({opciones.metodo}, {len(copias)} hilo(s), {segundos:.0f} s)"
    )
    metricas = raiz / ".temporal" / "metricas"
    metricas.mkdir(parents=True, exist_ok=True)
    registro = {
        "metodo": opciones.metodo,
        "hilos": len(copias),
        "modulos": len(lista),
        "detectados": detectados,
        "vivos": len(vivos),
        "segundos": round(segundos, 1),
    }
    with (metricas / "sabotaje.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(registro) + "\n")
    return 1 if vivos else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # la consola de Windows usa cp1252 y no tiene «→»
    sys.exit(main())
