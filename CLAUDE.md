# Banco de Problemas — portal web de problemas de investigación

La comunidad propone problemas, los investigadores los validan, corrigen, fusionan y clasifican, y
cualquiera consulta los aprobados por nivel (pregrado, maestría, doctorado), institución y temática.
Empieza en la UCI (Cuba) y admite otras instituciones.
**Plan (fuente de verdad): `.claude/plans/plan-maestro.md`.**
**Estado, modo de trabajo y fase actual: `docs/mapa/estado.md`** (el hook de inicio lo resume).

@docs/mapa/00-indice.md

## Principio rector
**Ni más ni menos de lo necesario.** Sin capas, abstracciones ni dependencias "por si acaso". Si Django
ya lo trae, se usa Django. Abstraer sin un segundo uso real es un bug, igual que duplicar.

Stack cerrado: Django + PostgreSQL + plantillas + CSS propio + htmx 2 + django-allauth + Docker.
**No se añade** React, API REST, Celery, Redis ni Elasticsearch sin un "sí" del dueño.

## Qué herramienta usar y cuándo
- **`CLAUDE.md`:** reglas que valen en toda sesión. Corto. Lo de una sola app va al `CLAUDE.md` de esa app.
- **`.claude/rules/`:** reglas de un tipo de archivo, con `paths`. Se cargan al tocar esos archivos.
  Lo que deba sobrevivir a una compactación va aquí en `CLAUDE.md`.
- **Skills:** procedimientos que se usan a veces.
  `/cerrar-paso` al terminar cada tarea, `/cerrar-fase` al terminar una fase, `/sabotear` si quedan
  vivos o se duda de un test, `/revisar-mapa` si el guardián falla, `diseno-banco` **antes** de tocar UI.
- **Hooks:** lo que debe cumplirse siempre, sin depender de la memoria de Claude. Si una regla se
  rompe dos veces, se convierte en hook o en test. Activos: resumen al iniciar, solo escribir en el
  proyecto, límite de líneas y guardián al terminar.
- **Revisión:** antes de cerrar una fase, Claude lee el diff en la sesión principal, con más cuidado
  si toca cuentas, permisos, adjuntos o despliegue.
- **Subagentes: PROHIBIDOS.** Ni `Agent` ni skills que abran uno (`/code-review`, `/security-review`,
  `/simplify`, `deep-research`). Todo lo hace Claude en la sesión principal. Bloqueado en
  `.claude/settings.json`; solo el dueño puede levantarlo.
- **Diseño:** antes de tocar UI, `diseno-banco` y `frontend-design:frontend-design` (autorizada por el dueño).

## Protocolo de búsqueda (OBLIGATORIO)
1. Mira el índice (arriba, ya cargado) y elige el mapa o la pieza.
2. Lee ese mapa o el `CLAUDE.md` de la app: te da la ruta exacta.
3. Lee solo el archivo necesario y, si basta, solo el rango de líneas.
4. Si el mapa no lo tiene: Grep acotado a la carpeta probable. Después **añade la entrada**.

**Prohibido:** Glob o Grep sobre todo el proyecto sin pasar por el mapa; leer carpetas enteras; abrir
`.venv/`, `media/`, `datos/` o `.temporal/` sin necesidad.

## Mapa siempre al día
- Crear, mover, renombrar o borrar un archivo obliga a actualizar su mapa **en el mismo paso**.
- `node scripts/guardian.mjs` comprueba mapa, archivos y líneas. Un hook lo ejecuta al terminar cada
  respuesta: si falla, se corrige antes de cerrar.

## Modos de trabajo (el dueño elige; su palabra manda sobre todo)
- **Paso a paso (por defecto):** se trabaja la fase y, al cerrarla, se espera su visto bueno.
- **Automático:** el dueño duerme. **Cero preguntas**: se decide lo más prudente, simple y reversible
  y se anota en `decisiones.md` como "provisional, pendiente del dueño".
- **Modelo y esfuerzo:** al empezar cada fase, decir "pon el modelo X con el esfuerzo Y" y esperar
  confirmación (tabla en el plan). En automático no se para: se anota y se sigue.

## Todo en D: (C: sin espacio) y limpieza
- Todo lo generado va dentro de esta carpeta: temporales, cachés y salidas en `.temporal/`. Nunca el
  scratchpad de C ni `/tmp`.
- La basura regenerable se borra sola con `scripts/limpiar.mjs`. Nunca se borra código, `datos/`,
  `media/` ni respaldos sin un "sí" del dueño.

## Código
- **Idioma:** código, nombres y docs en español **sin tildes ni ñ** en identificadores y nombres de
  archivo. Textos para el usuario en español correcto.
- **Límite de líneas:** aviso a partir de 500, máximo 600. Es un tope: nunca se rellena un archivo.
  Al acercarse, se divide por responsabilidad.
- `flujo.py`, `permisos.py` y `validadores.py` son **puros**: sin ORM, red, archivos ni reloj.
- Las reglas de negocio viven en `servicios.py`. Las vistas son finas.
- **Nada escrito a mano:** números con significado y estados van en constantes con nombre.
- Comentarios cortos y solo para el porqué; lo largo va a `docs/mapa/decisiones.md`.

## Seguridad (no se negocia)
- Toda vista privada comprueba permisos **en el servidor**, usando `permisos.py`.
- El catálogo público solo consulta estados públicos. El correo del autor nunca se muestra.
- Adjuntos: se valida el contenido real, se guardan fuera de `static` y se sirven por una vista con permiso.
- Sin CDN ni recursos externos. Secretos solo en `.env`, que nunca se lee ni se sube.

## Diagnosticar sin inventar
- Antes de llamar "bug" a algo, mira **quién lo llama**: sin llamador vivo es código muerto.
- Un test que cubre un fallo se ve **rojo sin el arreglo** antes de darlo por bueno.
- Se juzga un test por su código de salida real, nunca con `| tail`.

## Comandos
- `node scripts/verificar.mjs [--rapido]`: guardián, tests de scripts, ruff, mypy, Django y pytest.
- `node scripts/cerrar.mjs paso` | `fase [--desde <rama>]`: formato, verificar, sabotaje, limpieza, respaldo.
- `python scripts/sabotaje.py [parte …] [--cambiados | --desde <rama>] [--hilos 3] [--contar]`.
- `node scripts/limpiar.mjs [--simular]`.

## Definición de "terminado" (cada paso)
1. `node scripts/cerrar.mjs paso` en verde, con **0 vivos** en la lógica crítica tocada.
2. Mapa al día. Commit pequeño, convencional, en español: `feat(problemas): aprobar propuesta`.
3. Si hubo sabotaje, en el cuerpo del commit: `sabotaje: N detectados, 0 vivos`.

## Git
- Commit por paso (`git add <rutas>`, nunca `-A` a ciegas). Una rama por fase (`fase-01-base`).
- Nunca `--force`, nunca `reset --hard`. Al cerrar la fase, además, respaldo `git bundle` en
  `D:\Respaldos\Banco-de-problemas\` (lo hace `cerrar.mjs fase`).
- **Autor `Devpoh` (ya en la configuración local de git) y sin línea `Co-Authored-By`** (decisión del
  dueño, 2026-12-09).
- Remoto `github.com/Devpoh/banco_problemas`, **público**: nada de secretos ni datos reales de personas.

## GitHub profesional (regla del dueño: se cumple siempre)
Un trabajo no está terminado hasta que GitHub lo refleja:
1. **Hito** por módulo o fase, con título uniforme (`Fase N · Nombre`) y descripción.
2. **Incidencia** dentro del hito con «Objetivo», lista de tareas, etiquetas (`backend`, `interfaz`,
   `seguridad`, `herramientas`, `documentacion`) y sus commits. Se marca lo hecho; nunca lo no probado.
3. Commits que citan su incidencia (`Refs #8`). Hito e incidencia se cierran cuando el dueño lo aprueba.
4. **README**, descripción y temas del repositorio al día en `main`.
5. Sin fechas falsas: GitHub muestra cuándo se hizo cada cosa.

## Respuestas al dueño
Concisas, en español, sin tablas largas: listas o prosa corta.

<!-- Mantener por debajo de 150 líneas. Lo que solo afecte a una carpeta va a .claude/rules/ con paths o al CLAUDE.md de su app. -->
