"""Motor del autosabotaje y lectura de cobertura: cada regla se prueba con su caso."""

import sabotaje_cobertura as cobertura
import sabotaje_motor as motor


def nombres(codigo: str) -> list[str]:
    return [nombre for _, _, nombre in motor.sabotajes_de(codigo)]


def test_una_comparacion_se_sabotea_cambiando_su_operador() -> None:
    codigo = "def f(a, b):\n    return a < b\n"
    assert nombres(codigo) == ["< → <="]
    assert "a <= b" in motor.aplicar(codigo, 0)


def test_aritmetica_logica_y_not_tienen_su_sabotaje() -> None:
    assert nombres("x = a + b\n") == ["+ → -"]
    assert nombres("x = a and b\n") == ["and → or"]
    assert nombres("x = not a\n") == ["quita el not"]
    assert "= a" in motor.aplicar("x = not a\n", 0)


def test_booleanos_y_numeros_se_cambian_pero_las_constantes_con_nombre_no() -> None:
    assert nombres("x = True\n") == ["True → False"]
    assert nombres("x = 5\n") == ["número + 1"]
    assert nombres("LIMITE = 5\n") == []
    assert nombres("LIMITE: int = 5\n") == []


def test_min_max_any_all_se_intercambian() -> None:
    assert nombres("x = min(a, b)\n") == ["min → max"]
    assert nombres("x = all(a)\n") == ["all → any"]


def test_una_guarda_con_salida_se_quita_pero_un_if_con_else_no() -> None:
    guarda = "def f(x):\n    if x:\n        return 1\n    return 2\n"
    assert "quita la guarda" in nombres(guarda)
    assert "quita la guarda" not in nombres("if x:\n    y = 1\nelse:\n    y = 2\n")
    assert "if False:" in motor.aplicar(guarda, nombres(guarda).index("quita la guarda"))


def test_aplicar_solo_cambia_el_sabotaje_pedido() -> None:
    codigo = "def f(a, b):\n    return a + b - 1\n"
    primero, segundo = motor.aplicar(codigo, 0), motor.aplicar(codigo, 1)
    assert primero != segundo
    assert primero != codigo and segundo != codigo


def test_sabotaje_ignorar_salta_ese_sabotaje_y_con_nombre_solo_ese() -> None:
    sin_nombre = "x = a + 1  # sabotaje-ignorar: — equivalente\n"
    assert nombres(sin_nombre) == []
    con_nombre = "x = a + 1  # sabotaje-ignorar: + → - — el signo da igual aquí\n"
    assert nombres(con_nombre) == ["número + 1"]
    assert motor.ignorado("x = 1  # sabotaje-ignorar", "número + 1") is True
    assert motor.ignorado("x = 1", "número + 1") is False


def test_sentencia_de_devuelve_el_rango_de_la_sentencia_mas_pequena() -> None:
    codigo = "def f(x):\n    y = (\n        x + 1\n    )\n    return y\n"
    assert motor.sentencia_de(codigo, 3) == (
        2,
        4,
    )  # la suma está en la 3, la sentencia empieza en la 2
    assert motor.sentencia_de(codigo, 5) == (5, 5)


def test_tests_para_distingue_vivo_al_instante_importacion_y_acotado() -> None:
    mapa = {
        10: {"pruebas/test_a.py::uno", "pruebas/test_b.py::otro"},
        20: {""},
        30: {"pruebas/test_a.py::dos"},
    }
    propios = ["pruebas/test_a.py"]
    assert cobertura.tests_para(mapa, 10, 10, propios) == ["pruebas/test_a.py::uno"]
    assert cobertura.tests_para(mapa, 99, 99, propios) == []  # nadie la ejecuta
    assert cobertura.tests_para(mapa, 20, 20, propios) is None  # corre al importar
    assert (
        cobertura.tests_para(mapa, 10, 30, propios) is None
    )  # el rango incluye una línea de importación
    assert cobertura.tests_para(mapa, 30, 30, propios) == ["pruebas/test_a.py::dos"]
