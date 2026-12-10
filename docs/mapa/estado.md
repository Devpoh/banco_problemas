# Estado

> Las cuatro primeras claves las lee el hook de inicio. Se actualiza al cerrar cada paso y cada fase.

modo: paso a paso
fase: 5c cerrada (2026-12-10) con el visto bueno del dueño para cerrar sus hitos e incidencias (#9, #12 a #15); reparto, partes, solicitudes de tesis, resolución con estado automático, documentos de apoyo y catálogo por partes. Falta el recorrido real del dueño en el navegador
modelo: la 5c se hizo con Sonnet 5.5 · high y advisor Opus 5.5; no hay fase siguiente en marcha
siguiente: el trabajo acaba aquí. La Fase 6 (producción) no se toca sin que el dueño lo pida. Queda su recorrido en el navegador de las Fases 1, 3, 4, 5, 5b (incluido htmx) y 5c; lo que encuentre se corrige. Si se retoma, subagentes PROHIBIDOS: la revisión se hace leyendo el diff en la sesión principal. Commits como Devpoh sin línea de Claude

## Cierre de la 5c (2026-12-10)
- Sabotaje de todo el proyecto: 291 detectados, 0 vivos (3 hilos, sin huella). Filtros de consultas a mano: 39 detectados, 0 vivos.
- El sabotaje en paralelo daba «detectados» falsos (copias con la misma base de pruebas): arreglado, ver `trampas.md`. Las cifras de commits anteriores salieron con ese fallo.

## Confirmado por el dueño (2026-12-10)
- Aprobadas las diez decisiones que estaban en esta lista (documentos, «Partes y tesis», catálogo y Fase 5); anotado en `decisiones.md`.
- `abrir-servidor.bat` se queda como está.

## Pendiente del dueño
- Recorrido en el navegador de las Fases 1, 3, 4, 5, 5b (incluido htmx) y 5c: aún sin hacer (2026-12-10).
- Siguen provisionales en `decisiones.md`, sin preguntar todavía: los avisos solo al autor (2026-11-22) y, de la 5c, lo de partes, solicitudes de tesis, lo público de una tesis, estado automático, liberar y resolver, documentos subidos por quien revisa y publicado sin asignado. También los puntos provisionales de la sección «Fase 5c» del plan maestro.
- Para la próxima vez que se toque `test_flujo.py` (517 líneas): dividirlo antes de añadir más.
- Servidor de producción (antes de la Fase 6).
- Clave de Resend y dominio verificado (antes de probar correos reales; sin ellos salen por consola).
- Nombre público del portal (antes del pulido visual final).
- Para la Fase 6 (anotado): limitar el tamaño total de la subida en el servidor web, y que el usuario de la base pueda crear la extensión `unaccent`.
