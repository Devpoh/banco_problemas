"""El sabotaje corre de verdad sobre un proyecto de juguete: mismos vivos con los dos métodos."""

import os
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest
import sabotaje

REGLAS = """\
LIMITE = 10


def descuento(total):
    if total > LIMITE:
        return total - 1
    return 0


def sin_test(x):
    return x + 1
"""
# No prueba el borde (total == LIMITE) y no llama a sin_test: ahí hay vivos a propósito.
PRUEBAS_FLOJAS = """\
from banco.flujo import descuento


def test_descuento_arriba_del_limite() -> None:
    assert descuento(11) == 10


def test_descuento_abajo_del_limite() -> None:
    assert descuento(5) == 0
"""
PRUEBAS_COMPLETAS = (
    PRUEBAS_FLOJAS
    + """

def test_descuento_justo_en_el_limite() -> None:
    assert descuento(10) == 0


def test_sin_test_ahora_si() -> None:
    from banco.flujo import sin_test

    assert sin_test(2) == 3
    assert sin_test(0) == 1
"""
)
SONDA_DE_COPIA = """\
from pathlib import Path

import banco


def test_banco_viene_de_la_copia() -> None:
    assert Path(banco.__file__).resolve().is_relative_to(Path.cwd().resolve())
"""


@pytest.fixture
def juguete(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    # Cada sabotaje lanza un pytest: el juguete solo necesita la cobertura, no todos los plugins.
    monkeypatch.setenv("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1")
    monkeypatch.setenv("PYTEST_PLUGINS", "pytest_cov.plugin")
    (tmp_path / "banco").mkdir()
    (tmp_path / "banco" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "banco" / "flujo.py").write_text(REGLAS, encoding="utf-8")
    (tmp_path / "pruebas").mkdir()
    (tmp_path / "pruebas" / "test_flujo.py").write_text(PRUEBAS_FLOJAS, encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        '[tool.pytest.ini_options]\npythonpath = ["."]\n', encoding="utf-8"
    )
    return tmp_path


def lanzar(raiz: Path, capsys: pytest.CaptureFixture[str], *extra: str) -> tuple[int, str]:
    codigo = sabotaje.main(["--sin-huella", *extra], raiz=raiz)
    return codigo, capsys.readouterr().out


def vivos_de(salida: str) -> set[str]:
    return set(re.findall(r"^VIVO: (.+)$", salida, re.MULTILINE))


def test_los_dos_metodos_dan_los_mismos_vivos_y_el_dirigido_marca_lo_que_nadie_ejecuta(
    juguete: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    codigo_a, clasico = lanzar(juguete, capsys, "--metodo", "clasico")
    codigo_b, dirigido = lanzar(juguete, capsys, "--metodo", "dirigido", "--hilos", "2")
    assert (codigo_a, codigo_b) == (1, 1)  # hay vivos: sale con 1
    sin_marca = {v.replace(" (ningún test ejecuta esa línea)", "") for v in vivos_de(dirigido)}
    assert vivos_de(clasico) == sin_marca
    assert len(vivos_de(dirigido)) == 3  # `>` → `>=` en el borde y las dos de sin_test
    assert any("> → >=" in v for v in vivos_de(dirigido))
    sin_test = [v for v in vivos_de(dirigido) if "ningún test ejecuta esa línea" in v]
    assert len(sin_test) == 2
    assert "4/7 detectados" in clasico and "4/7 detectados" in dirigido


def test_con_las_pruebas_completas_no_queda_ningun_vivo_y_la_huella_salta_el_modulo(
    juguete: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (juguete / "pruebas" / "test_flujo.py").write_text(PRUEBAS_COMPLETAS, encoding="utf-8")
    assert sabotaje.main([], raiz=juguete) == 0  # sin --sin-huella: la guarda al terminar
    assert "7/7 detectados" in capsys.readouterr().out
    assert sabotaje.main([], raiz=juguete) == 0
    assert "se salta" in capsys.readouterr().out
    # Si cambia el test, la huella ya no vale y se vuelve a sabotear.
    (juguete / "pruebas" / "test_flujo.py").write_text(
        PRUEBAS_COMPLETAS + "\n# cambio\n", encoding="utf-8"
    )
    assert sabotaje.main(["--contar"], raiz=juguete) == 0
    salida = capsys.readouterr().out
    assert "se salta" not in salida  # la huella ya no vale: el módulo vuelve a la lista
    assert "RESULTADO: 7 sabotajes posibles" in salida


def test_si_los_tests_ya_fallan_sin_sabotaje_es_andamio_roto(
    juguete: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (juguete / "pruebas" / "test_flujo.py").write_text(
        PRUEBAS_FLOJAS.replace("== 10", "== 99"), encoding="utf-8"
    )
    codigo, salida = lanzar(juguete, capsys, "--metodo", "clasico")
    assert codigo == 2
    assert "ANDAMIO ROTO" in salida


def test_cada_copia_importa_su_propio_codigo_y_no_el_del_repo(tmp_path: Path) -> None:
    # Si importara el repo, ningún sabotaje aplicado en la copia llegaría a ejecutarse.
    copia = sabotaje.crear_copias(sabotaje.RAIZ, tmp_path / "copias", 1)[0]
    (copia / "pruebas" / "test_sonda_copia.py").write_text(SONDA_DE_COPIA, encoding="utf-8")
    pasa, _ = sabotaje.correr(
        sabotaje.python_del_venv(sabotaje.RAIZ),
        copia,
        ["pruebas/test_sonda_copia.py"],
        dict(os.environ),
    )
    assert pasa


def test_cada_copia_usa_su_propia_base_de_datos(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Compartiéndola, dos pytest a la vez chocaban y el choque contaba como «detectado».
    bases = []

    def falso(orden: list[str], **opciones: Any) -> subprocess.CompletedProcess[bytes]:
        bases.append(opciones["env"].get("POSTGRES_DB"))
        return subprocess.CompletedProcess(orden, 0, b"")

    monkeypatch.setattr(sabotaje.subprocess, "run", falso)
    for numero in range(3):
        sabotaje.correr("python", tmp_path / f"copia-{numero}", [], {"POSTGRES_DB": "banco"})
    assert len(set(bases)) == 3


def test_contar_no_ejecuta_nada_y_el_repo_no_se_toca(
    juguete: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    antes = (juguete / "banco" / "flujo.py").read_text(encoding="utf-8")
    codigo, salida = lanzar(juguete, capsys, "--contar")
    assert codigo == 0
    assert "RESULTADO: 7 sabotajes posibles" in salida
    assert (juguete / "banco" / "flujo.py").read_text(encoding="utf-8") == antes


def test_ningun_modulo_con_logica_del_repo_se_salta_en_silencio() -> None:
    # Pasó dos veces: un módulo nuevo fuera de la lista o sin su test salía como «0 vivos».
    raiz = Path(sabotaje.RAIZ)
    saboteados = {modulo.stem for modulo, _ in sabotaje.objetivos(raiz)}
    con_logica = {
        modulo.stem
        for modulo in (raiz / "banco").rglob("*.py")
        if modulo.stem.split("_")[0]
        in {"flujo", "permisos", "validadores", "servicios", "consultas", "formularios", "correos"}
    }
    assert "servicios_resolucion" in con_logica
    assert con_logica - saboteados == set()
