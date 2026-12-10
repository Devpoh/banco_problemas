# Scripts, hooks, reglas y skills

Secciones: Scripts · Hooks · Reglas · Skills · Plan y ajustes

## Scripts
- `scripts/guardian.mjs` — guardián: archivos sin mapa, entradas rotas, piezas sin CLAUDE.md, archivos > 600 líneas y mapas por encima de su tope [mapa, límite]
- `scripts/utilidadesArchivos.mjs` — límites (500/600, topes de mapas), contar líneas, texto o exento; lo comparten guardián y hooks
- `scripts/rutasPermitidas.mjs` — decide si una ruta queda dentro de una carpeta mirando enlaces y junctions [dentroDeReal]
- `scripts/revisarAjustes.mjs` — reglas de seguridad de los permisos de `settings.json`, en código [permisos]
- `scripts/resumenInicio.mjs` — arma el resumen corto que da el hook de arranque [SessionStart]
- `abrir-servidor.bat` — doble clic: arranca todo con `dev.mjs` y abre el navegador [servidor, abrir, iniciar]
- `package.json` — atajo `npm run dev`; sin dependencias de Node
- `scripts/cargar_demo.mjs` — lo lanza `INICIAR.bat`: espera al portal, carga los datos de ejemplo una vez y abre el navegador [datos de ejemplo, demo]
- `scripts/dev.mjs` — arranca con el PostgreSQL 17 del equipo una base propia en `datos/postgres/data` (puerto 54318), migra y levanta Django; Ctrl+C apaga todo [servidor, npm run dev]
- `scripts/verificar.mjs` — verificación completa y rápida; escribe métricas en `.temporal/metricas/`
- `scripts/cerrar.mjs` — cierre de paso y de fase con salida corta y respaldo `git bundle` comprobado
- `scripts/limpiar.mjs` — lista cerrada de basura; nunca código, `datos/`, `media/` ni git
- `scripts/iconos.mjs` — genera `static/img/iconos.svg` con los iconos de Lucide que usan las plantillas; para añadir uno, se escribe su nombre en la lista [iconos, sprite]
- `scripts/sabotaje.py` — orquestador del sabotaje: copias en `.temporal/sabotaje/`, hilos, huella y métricas [mutación]
- `scripts/sabotaje_motor.py` — genera y aplica los sabotajes sobre el AST
- `scripts/sabotaje_cobertura.py` — elige qué tests corren para cada sabotaje

## Hooks
- `.claude/hooks/alEmpezar.mjs` — SessionStart: resume modo, fase, git y último verificar
- `.claude/hooks/soloEnProyecto.mjs` — PreToolUse: deniega escribir fuera del proyecto y de `~/.claude`
- `.claude/hooks/limiteLineas.mjs` — PostToolUse: avisa desde 501 líneas y exige dividir desde 601
- `.claude/hooks/alTerminar.mjs` — Stop: ejecuta el guardián y no deja terminar si falla

## Reglas
- `.claude/rules/mapas.md` — formato y límites de la red de mapas
- `.claude/rules/pruebas.md` — cómo escribir tests y autosabotaje
- `.claude/rules/entorno-local.md` — Windows, todo en D:, dependencias y secretos
- `.claude/rules/django.md` — dónde va cada cosa en Django y cómo cambiar estados
- `.claude/rules/frontend.md` — plantillas, CSS, htmx y CSP

## Skills
- `.claude/skills/cerrar-paso/SKILL.md` — cierra una tarea con verificación, sabotaje y commit
- `.claude/skills/cerrar-fase/SKILL.md` — cierra una fase con verificación completa y respaldo
- `.claude/skills/sabotear/SKILL.md` — método para llegar a 0 vivos
- `.claude/skills/revisar-mapa/SKILL.md` — audita y repara los mapas
- `.claude/skills/diseno-banco/SKILL.md` — lenguaje visual y UX; se usa junto a `frontend-design`
- `.claude/skills/frontend-design/SKILL.md` — guía oficial de diseño visual distintivo (copiada del plugin oficial); se lee antes de tocar UI [diseño]
- `.claude/skills/frontend-design/LICENSE.txt` — licencia de esa skill

## Plan y ajustes
- `.claude/plans/plan-maestro.md` — plan aprobado
- `.claude/settings.json` — permisos, hooks y plugin `frontend-design` activo
