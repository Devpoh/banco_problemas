# Estado

> Las cuatro primeras claves las lee el hook de inicio. Se actualiza al cerrar cada paso y cada fase.

modo: paso a paso
fase: 5c — primera entrega (reparto, historial, contadores y plazo) hecha, probada en navegador (2026-12-09) e integrada en `main` por el PR #11 (f0c28f6) con `verificar` en verde; la segunda va por módulos, cada uno con su hito: partes (#9, código hecho y probado: modelo `Parte`, migraciones 0006 y 0007, el nivel vive solo en las partes, proponer con partes sugeridas y revisar con partes; falta recorrerlo en navegador y el visto bueno del dueño), solicitudes de tesis (#12, código y tests hechos: solicitar con tutor, aceptar, rechazar, historial, correo, bandeja y campana, y la sección de Mis propuestas; las cinco pantallas se revisaron en capturas de Edge a 360 y 1280 px (2026-12-10), sin desborde; falta el recorrido real del dueño; sigue el módulo 3), resolución y estado automático (#13, paso A hecho: el estado de lo publicado se calcula desde sus partes y el cambio manual de seguimiento desapareció; paso B1 hecho: servicios `liberar` y `resolver` con año y referencia, migración 0009 y solicitud «liberada»; falta el paso B2: las pantallas para liberar y resolver), documentos de apoyo (#14) y catálogo y ficha (#15). El desborde horizontal del catálogo en móvil (135 px a 390 px) está arreglado en la rama con `minmax(0, 1fr)` en `.resultados` y `.tarjetas`; falta rever 360 px y 1280 px en navegador real. La 5b (rediseño) está aprobada por el dueño (2026-12-09); entorno de desarrollo montado en este PC y `verificar` completo en verde (2026-12-09); no se corrieron sabotaje ni respaldo de la 5b
modelo: la Fase 5c va con Sonnet 5.5 · high y advisor Opus 5.5, elegido por el dueño
siguiente: el dueño autorizó (2026-12-09) que Claude integre en `main` los PR con todo en verde, y `main` ya bloquea force-push y borrado. Segunda entrega en la rama `fase-05c-reparto-partes`: partes, tesis con tutor, constancia de la solución, primera parte rellenada y estado automático. Commits como Devpoh sin línea de Claude e hito de GitHub por módulo. Antes de producción, hacer el recorrido real de las Fases 1, 3, 4, 5 y 5b, incluido htmx. Subagentes PROHIBIDOS: la revisión se hace leyendo el diff en la sesión principal

## Pendiente del dueño
- Servidor de producción (antes de la Fase 6).
- Clave de Resend y dominio verificado (antes de probar correos reales; sin ellos salen por consola).
- Nombre público del portal (antes del pulido visual final).
- Confirmar las decisiones provisionales de la Fase 5 (ver `decisiones.md`): el detalle público da 404 a lo no público incluso al autor, el crédito público incluye a los autores de lo fusionado y el presupuesto de `verificar` sube a 120 s.
- Para la Fase 6 (anotado): limitar el tamaño total de la subida en el servidor web, y que el usuario de la base pueda crear la extensión `unaccent`.
