# Índice del mapa — léelo antes de buscar nada

> Se carga en cada sesión. Máximo 120 líneas. Entradas `` `ruta` — qué hace ``. Lo marcado `(pendiente)` aún no existe.

## Mapas de la red
- `docs/mapa/arquitectura.md` — apps, carpetas, modelo de datos y reglas de dependencia [estructura, piezas]
- `docs/mapa/scripts-y-hooks.md` — scripts, hooks, reglas, skills y ajustes [herramientas, .claude]
- `docs/mapa/pruebas.md` — cómo se prueba: niveles, sabotaje y matriz de permisos [tests, mutación]
- `docs/mapa/decisiones.md` — decisiones técnicas y del dueño: qué, por qué y fecha [ADR]
- `docs/mapa/trampas.md` — bugs conocidos y trampas de las herramientas de este PC [errores]
- `docs/mapa/estado.md` — **modo de trabajo, fase actual, modelo recomendado y qué sigue** [📍 Estado]

## Documentos
- `.claude/plans/plan-maestro.md` — requisitos, tecnologías, estados, estructura y fases [plan]
- `CLAUDE.md` — reglas de trabajo (siempre cargado); `CLAUDE.local.md` — preferencias privadas (ignorado)

## Quiero hacer X → ve a Y
- Empezar o retomar trabajo → `estado.md` y la fase en el plan maestro
- Entender dónde va cada archivo → `arquitectura.md`
- Cerrar un paso o una fase → skills `/cerrar-paso` y `/cerrar-fase`
- Probar que los tests sirven → skill `/sabotear` y `pruebas.md`
- Tocar plantillas o CSS → skills `diseno-banco` y `frontend-design`
- Revisar cambios → leer `git diff` en la sesión principal; **subagentes prohibidos**
- Algo raro en los tests, el entorno o los hooks → `trampas.md` y regla `.claude/rules/entorno-local.md`

## Estado de las fases
- Fase 0 — laboratorio: cerrada (2026-11-22)
- Fase 1 — base: cerrada a falta del recorrido del dueño
- Fase 2 — núcleo: cerrada, con el visto bueno del dueño
- Fase 3 — proponer: cerrada a falta del recorrido en navegador
- Fase 4 — revisar: cerrada por el dueño, a falta del recorrido en navegador
- Fase 5 — catálogo público: cerrada a falta del recorrido en navegador (htmx)
- Fase 5b — rediseño visual: aprobada por el dueño y verificada; sin sabotaje ni respaldo
- Fase 5c — reparto y partes: cerrada (2026-12-10), a falta del recorrido del dueño en navegador
- Fase 5d — correcciones del recorrido: cerrada (2026-12-10)
- Fase 6 — producción: en pausa; no se toca sin que el dueño lo pida (pide Opus 5.5 · high)
