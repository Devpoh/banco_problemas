"""Motor del autosabotaje (pruebas de mutación por AST): rompe la lógica una cosa cada vez.

Un sabotaje que sobrevive es un test que falta. No toca comentarios ni
textos, ni las constantes con nombre (`LIMITE = 5` es una decisión documentada, no lógica).
`# sabotaje-ignorar: <sabotaje> — motivo` en la línea salta ese sabotaje (equivalente de verdad).
"""

import ast

COMPARACIONES = {
    ast.Lt: (ast.LtE, "< → <="), ast.LtE: (ast.Lt, "<= → <"),
    ast.Gt: (ast.GtE, "> → >="), ast.GtE: (ast.Gt, ">= → >"),
    ast.Eq: (ast.NotEq, "== → !="), ast.NotEq: (ast.Eq, "!= → =="),
    ast.In: (ast.NotIn, "in → not in"), ast.NotIn: (ast.In, "not in → in"),
    ast.Is: (ast.IsNot, "is → is not"), ast.IsNot: (ast.Is, "is not → is"),
}  # fmt: skip
ARITMETICA = {
    ast.Add: (ast.Sub, "+ → -"), ast.Sub: (ast.Add, "- → +"),
    ast.Mult: (ast.Div, "* → /"), ast.Div: (ast.Mult, "/ → *"),
}  # fmt: skip
LOGICOS = {ast.And: (ast.Or, "and → or"), ast.Or: (ast.And, "or → and")}
NOMBRES = {"min": "max", "max": "min", "any": "all", "all": "any"}
SALIDAS = (ast.Return, ast.Raise, ast.Continue, ast.Break)


def _es_constante_con_nombre(nodo: ast.Assign | ast.AnnAssign) -> bool:
    objetivos = nodo.targets if isinstance(nodo, ast.Assign) else [nodo.target]
    return all(isinstance(o, ast.Name) and o.id.isupper() for o in objetivos)


class Saboteador(ast.NodeTransformer):
    """Recorre el árbol y apunta cada sabotaje posible; si `objetivo` es su índice, lo aplica."""

    def __init__(self, objetivo: int | None = None) -> None:
        self.objetivo = objetivo
        self.puntos: list[tuple[int, str]] = []

    def _punto(self, nodo: ast.AST, nombre: str, sustituto):
        indice = len(self.puntos)
        self.puntos.append((nodo.lineno, nombre))
        return sustituto() if indice == self.objetivo else None

    def visit_Assign(self, nodo):
        return nodo if _es_constante_con_nombre(nodo) else self.generic_visit(nodo)

    visit_AnnAssign = visit_Assign

    def visit_Compare(self, nodo):
        self.generic_visit(nodo)
        for i, op in enumerate(nodo.ops):
            if type(op) in COMPARACIONES:
                nuevo_op, nombre = COMPARACIONES[type(op)]

                def sustituto(i=i, nuevo_op=nuevo_op):
                    ops = list(nodo.ops)
                    ops[i] = nuevo_op()
                    return ast.Compare(nodo.left, ops, nodo.comparators)

                nuevo = self._punto(nodo, nombre, sustituto)
                if nuevo is not None:
                    return nuevo
        return nodo

    def _cambiar_op(self, nodo, tabla, crear):
        self.generic_visit(nodo)
        if type(nodo.op) not in tabla:
            return nodo
        nuevo_op, nombre = tabla[type(nodo.op)]
        return self._punto(nodo, nombre, lambda: crear(nuevo_op())) or nodo

    def visit_BinOp(self, nodo):
        return self._cambiar_op(nodo, ARITMETICA, lambda op: ast.BinOp(nodo.left, op, nodo.right))

    def visit_BoolOp(self, nodo):
        return self._cambiar_op(nodo, LOGICOS, lambda op: ast.BoolOp(op, nodo.values))

    def visit_UnaryOp(self, nodo):
        self.generic_visit(nodo)
        if isinstance(nodo.op, ast.Not):
            return self._punto(nodo, "quita el not", lambda: nodo.operand) or nodo
        return nodo

    def visit_Constant(self, nodo):
        if isinstance(nodo.value, bool):
            nombre = f"{nodo.value} → {not nodo.value}"
            return self._punto(nodo, nombre, lambda: ast.Constant(not nodo.value)) or nodo
        if isinstance(nodo.value, int | float):
            return self._punto(nodo, "número + 1", lambda: ast.Constant(nodo.value + 1)) or nodo
        return nodo

    def visit_Name(self, nodo):
        if isinstance(nodo.ctx, ast.Load) and nodo.id in NOMBRES:
            otro = NOMBRES[nodo.id]
            return (
                self._punto(nodo, f"{nodo.id} → {otro}", lambda: ast.Name(otro, ast.Load())) or nodo
            )
        return nodo

    def visit_If(self, nodo):
        # La guarda se apunta antes que su interior para que el índice no dependa del recorrido.
        es_guarda = not nodo.orelse and isinstance(nodo.body[-1], SALIDAS)
        if es_guarda:
            sustituto = lambda: ast.If(ast.Constant(False), nodo.body, [])  # noqa: E731
            nuevo = self._punto(nodo, "quita la guarda", sustituto)
            if nuevo is not None:
                return nuevo
        return self.generic_visit(nodo)


def ignorado(linea: str, nombre: str) -> bool:
    marca = "sabotaje-ignorar"
    if marca not in linea:
        return False
    cual = linea.partition(marca)[2].lstrip(":").partition("—")[0].strip()
    return not cual or nombre.startswith(cual)


def sabotajes_de(codigo: str) -> list[tuple[int, int, str]]:
    """(índice, línea, nombre) de cada sabotaje posible, sin los marcados como equivalentes."""
    saboteador = Saboteador()
    saboteador.visit(ast.parse(codigo))
    lineas = codigo.splitlines()
    return [
        (i, linea, nombre)
        for i, (linea, nombre) in enumerate(saboteador.puntos)
        if not ignorado(lineas[linea - 1], nombre)
    ]


def aplicar(codigo: str, indice: int) -> str:
    arbol = Saboteador(indice).visit(ast.parse(codigo))
    return ast.unparse(ast.fix_missing_locations(arbol))


def sentencia_de(codigo: str, linea: int) -> tuple[int, int]:
    """Rango (inicio, fin) de la sentencia más pequeña que contiene `linea`.

    La cobertura apunta al inicio de cada sentencia, pero un sabotaje puede estar en una línea
    posterior de la misma sentencia: se buscan los tests de todo el rango."""
    mejor = (linea, linea)
    ancho = None
    for nodo in ast.walk(ast.parse(codigo)):
        if isinstance(nodo, ast.stmt):
            inicio, fin = nodo.lineno, nodo.end_lineno or nodo.lineno
            if inicio <= linea <= fin and (ancho is None or fin - inicio < ancho):
                mejor, ancho = (inicio, fin), fin - inicio
    return mejor
