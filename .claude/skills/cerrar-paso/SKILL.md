---
name: cerrar-paso
description: Cierra un paso de trabajo del Banco de problemas con un solo comando - formato, verificación rápida, autosabotaje de la lógica crítica tocada con 0 vivos y limpieza de basura - y hace el commit convencional en español. Úsala cada vez que termines una tarea o subtarea, antes de empezar la siguiente.
---

# Cerrar paso

1. `node scripts/cerrar.mjs paso`. Hace, en este orden: `ruff format` y `ruff check --fix` de lo cambiado,
   `verificar --rapido`, autosabotaje de `flujo`, `permisos` y `validadores` si cambiaron, con 3 hilos y limpieza de basura. Imprime ~6 líneas.
   Si dice `PASO CON PROBLEMAS`, se corrige y se repite: no se hace commit en rojo.
2. **Vivos:** cada `VIVO` es un test que falta (skill `/sabotear`). Se escribe y se repite hasta 0.
3. Cada archivo creado, movido o borrado está en su mapa (`docs/mapa/` o el `CLAUDE.md` de su pieza).
   El guardián lo comprueba dentro de `verificar`.
4. Si se tomó una decisión técnica, una línea en `docs/mapa/decisiones.md` (en modo automático, marcada
   "provisional, pendiente del dueño"). Si apareció una trampa, a `docs/mapa/trampas.md`.
5. Actualiza `docs/mapa/estado.md` (las 4 primeras líneas las lee el hook de inicio).
6. Commit pequeño, en español, convencional: `tipo(ámbito): descripción en minúsculas`
   (`feat`, `fix`, `refactor`, `docs`, `test`, `chore`). Solo los archivos del paso (`git add <rutas>`,
   nunca `-A` a ciegas). En el cuerpo: la línea `sabotaje: N detectados, 0 vivos` que imprime el cierre.
7. Resume en 2-3 líneas qué quedó hecho. En modo paso a paso, espera el "dale".
