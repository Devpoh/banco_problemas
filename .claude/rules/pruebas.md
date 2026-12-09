---
paths:
  - "pruebas/**"
  - "banco/**/*.py"
  - "scripts/**"
---

# Reglas — Pruebas (y las formas en que un test verde no prueba nada)

- Cada función de `flujo`, `permisos` y `validadores` tiene su test; los nombres describen el
  comportamiento en español: `test_rechazar_sin_motivo_falla`, `test_investigador_de_otra_institucion_no_revisa`.
- Casos límite siempre: vacío, cero, el valor justo en el borde (`<` frente a `<=`), textos con
  acentos y ñ, archivo de exactamente 10 MB, cuarto adjunto, cada rol y cada estado.
- Datos de prueba con constructores pequeños, nunca objetos enormes.
- Toda URL nueva entra en la matriz rol × URL. Nada privado puede aparecer en el catálogo público.
- Presupuesto: `verificar` completo < 120 s, rápido < 30 s.

## Las trampas
1. **Un test que no puede fallar no prueba nada.** Se ve rojo sin el arreglo antes de darlo por bueno.
2. **Un `if` en un test es un camino que quizá nunca corre.** Si el montaje debe producir la condición, es un `assert`.
3. **Comparar `None == None`** pasa aunque la operación fallara: exigir que los resultados existan antes de compararlos.
4. **Un 200 no prueba permisos:** comprobar también el contenido y que el dato ajeno no aparece.

## Autosabotaje (obligatorio)
- Cada paso: `flujo`, `permisos` y `validadores` con **0 vivos**. Cada fase: además `servicios`,
  `consultas`, `formularios` y `correos`, con `--desde <rama anterior>`. Método en `/sabotear`.
- `flujo`, `permisos` y `validadores` no importan el ORM ni tocan la base de datos.
- Un archivo con 0 vivos se salta mientras ni él, ni su test, ni los scripts del sabotaje cambien (huella).
- Siempre en copias dentro de `.temporal/sabotaje/`, nunca en el repo. Una sola tanda a la vez, en primer plano.
- Primero una pasada SIN sabotaje: si ya hay rojos, el andamio está roto y los "cazados" mienten.
- `# sabotaje-ignorar: <sabotaje> — motivo` solo para equivalentes de verdad, y explicando por qué.
- Los tests de `banco/<pieza>/<modulo>.py` van en `pruebas/<pieza>/test_<modulo>.py` (o el sabotaje no los ve).
