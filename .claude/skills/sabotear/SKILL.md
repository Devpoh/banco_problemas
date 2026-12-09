---
name: sabotear
description: Autosabotaje del Banco de problemas (pruebas de mutación propias) - rompe a propósito la lógica para demostrar que los tests sirven, y guía hasta dejar 0 sabotajes vivos. Úsala antes de /cerrar-paso o de cualquier commit que toque lógica de banco/, al cerrar una fase, y cuando alguien pregunte "¿los tests sirven?". El dueño lo exige en todos los pasos.
---

# Sabotear

## Por qué existe
Un test que nunca falla no prueba nada. Un paso **no está terminado** hasta tener **0 vivos**.
Cada paso sabotea `flujo`, `permisos` y `validadores` (puros, tardan segundos). Cada fase suma
`servicios`, `consultas`, `formularios` y `correos`. Vistas, plantillas y settings se cubren con la
matriz rol × URL y el recorrido real.

## Herramienta
`python scripts/sabotaje.py [parte …] [--cambiados | --desde <rama>] [--hilos 3] [--metodo dirigido|clasico] [--contar] [--sin-huella]`
- Sabotea cada módulo saboteable de `banco/` que tenga su test (`pruebas/<pieza>/test_<modulo>.py`), en copias dentro
  de `.temporal/sabotaje/`. El repo nunca se rompe.
- `dirigido` (por defecto): cada sabotaje corre solo los tests que pasan por su línea; una línea que
  ningún test ejecuta es un vivo al instante. `clasico`: todos los tests del módulo (solo para la A/B).
- Rompe: comparaciones, `and`/`or`, `+ - * /`, `True`/`False`, `min`/`max`/`any`/`all`, números, `not` y
  guardas `if …: return/raise`. No toca constantes con nombre (son decisiones documentadas).
- `--contar` calcula cuántos hay antes de lanzar. Tandas de menos de 10 min; una a la vez, en primer plano.

## Qué hacer con cada VIVO (`VIVO: archivo:línea — sabotaje — código`)
1. **Hueco real** (lo más común): escribe el test del caso que falta. Suele ser un borde: `<` frente a
   `<=`, el valor justo en el límite, el mismo nombre con otra grafía. Si el error esperado es una
   excepción, comprueba también su mensaje, no solo que lance.
2. **"ningún test ejecuta esa línea"**: o falta un test, o es código muerto: si nadie lo llama, se quita.
3. **Código sobrante**: si romperlo no cambia nada porque otra parte ya lo cubre, quítalo.
4. **Equivalente de verdad**: `# sabotaje-ignorar: <sabotaje> — motivo`. Úsalo poco y explica el porqué.

## Cerrar
Repite sobre el archivo hasta 0 vivos y una pasada final de lo tocado. `cerrar.mjs` imprime la línea del
commit: `sabotaje: N detectados, 0 vivos`. Si una corrida se corta, el repo no debe haber cambiado.
