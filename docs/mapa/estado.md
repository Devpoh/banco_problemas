# Estado

> Las cuatro primeras claves las lee el hook de inicio. Se actualiza al cerrar cada paso y cada fase.

modo: paso a paso
fase: 5c cerrada (2026-12-10) con el visto bueno del dueño para cerrar sus hitos e incidencias (#9, #12 a #15); reparto, partes, solicitudes de tesis, resolución con estado automático, documentos de apoyo y catálogo por partes. Falta el recorrido real del dueño en el navegador
modelo: la 5c se hizo con Sonnet 5.5 · high y advisor Opus 5.5; no hay fase siguiente en marcha
siguiente: el trabajo acaba aquí. La Fase 6 (producción) no se toca sin que el dueño lo pida. Queda su recorrido en el navegador de las Fases 1, 3, 4, 5, 5b (incluido htmx) y 5c; lo que encuentre se corrige. Si se retoma, subagentes PROHIBIDOS: la revisión se hace leyendo el diff en la sesión principal. Commits como Devpoh sin línea de Claude

## Cierre de la 5c (2026-12-10)
- Sabotaje de todo el proyecto: 291 detectados, 0 vivos (3 hilos, sin huella). Filtros de consultas a mano: 39 detectados, 0 vivos.
- El sabotaje en paralelo daba «detectados» falsos (copias con la misma base de pruebas): arreglado, ver `trampas.md`. Las cifras de commits anteriores salieron con ese fallo.

## Pendiente del dueño
- Confirmar tres decisiones del módulo 4: un investigador no asignado no adjunta a lo publicado de su institución (la incidencia #14 lo pedía); el límite de 3 es común, así que si quien revisa llena los tres huecos y la devuelve, el autor no puede subir nada hasta que quien revisa quite algo; y los documentos se guardan con «Guardar cambios», sin botón propio.
- Confirmar tres decisiones del módulo 3 (paso B2): una constancia guardada no se corrige desde la pantalla, en las partes heredadas no se registra quién hizo la tesis y la pantalla de solicitudes pasó a llamarse «Partes y tesis».
- Confirmar del módulo 5: «Solicitar esta parte» se ve aunque no haya sesión; el permiso se comprueba al pulsar (lleva a entrar o a confirmar el correo).
- Para la próxima vez que se toque `test_flujo.py` (517 líneas): dividirlo antes de añadir más.
- Servidor de producción (antes de la Fase 6).
- Clave de Resend y dominio verificado (antes de probar correos reales; sin ellos salen por consola).
- Nombre público del portal (antes del pulido visual final).
- Confirmar las decisiones provisionales de la Fase 5 (ver `decisiones.md`): el detalle público da 404 a lo no público incluso al autor, el crédito público incluye a los autores de lo fusionado y el presupuesto de `verificar` sube a 120 s.
- Para la Fase 6 (anotado): limitar el tamaño total de la subida en el servidor web, y que el usuario de la base pueda crear la extensión `unaccent`.
