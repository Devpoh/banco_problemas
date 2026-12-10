# Estado

> Las cuatro primeras claves las lee el hook de inicio. Se actualiza al cerrar cada paso y cada fase.

modo: automático (pedido del dueño para la 5d, 2026-12-10)
fase: 5d en curso, rama `fase-05d-correcciones`, hito 15 e incidencia #20; paso 1 (nombre en las cuentas) cerrado en f06d19b y subido
modelo: Sonnet 5.5 con advisor
siguiente: paso 2, el aviso de errores arriba en proponer, corregir y revisar; después el recorrido en navegador, `/cerrar-fase`, integrar en `main` y borrar lo de la prueba. La Fase 6 no se toca. Subagentes PROHIBIDOS. Commits como Devpoh sin línea de Claude

## Hecho en la 5d
- PR #19 integrado en `main`.
- Paso 1: nombre y apellidos al registrarse, «Mi nombre» y freno al proponer, corregir y solicitar. Sin mirar todavía en el navegador (el registro con dos campos más debe caber sin scroll).

## Paso 2, ya pensado
- Un include `templates/_errores.html` para `formulario.html` y `revisar.html`, arriba, con un enlace `#id` a cada campo, `role="alert"`, `tabindex="-1"` y `autofocus`; sin JavaScript.
- La lista la arma `banco/problemas/formularios_errores.py` (con su `test_formularios_errores.py`, para que el sabotaje lo vea): generales, campos, filas de partes (`id_partes-N-campo`), grupos de casillas (`<auto_id>_0`) y, al revisar, también devolver, rechazar, fusionar y asignar.
- `scroll-margin-top` con `--alto-cabecera` para que la cabecera fija no tape el campo, y avisar de que hay que volver a elegir los archivos si se habían subido.

## Recorrido en navegador pendiente
- Copia en `localhost:8010` con `POSTGRES_DB=banco_recorrido` y `EMAIL_HOST` vacío; clave de prueba a las cuentas de ejemplo con un script en `.temporal/`. No tocar el portal del 8000 ni sus datos.
- Falta probar: móvil, rechazar, fusionar, liberar, panel de administración y lo nuevo de la 5d.
- Móvil: la ventana de Chrome no se estrecha y `X-Frame-Options` es DENY; para la copia del 8010, unos ajustes propios en `.temporal/` con `SAMEORIGIN` permiten un iframe de 360 px. Edge sin ventana: avisar antes (McAfee).

## Pendiente del dueño
- Recorrido en el navegador de las Fases 1, 3, 4, 5, 5b (incluido htmx), 5c y 5d.
- Provisionales en `decisiones.md`: las cuatro de la 5d; los avisos solo al autor (2026-11-22); de la 5c, partes, solicitudes de tesis, lo público de una tesis, estado automático, liberar y resolver, documentos de quien revisa y publicado sin asignado; y los puntos provisionales de «Fase 5c» del plan maestro.
- Al tocar `test_flujo.py` o `test_vistas_autor.py` (más de 500 líneas), dividirlos antes de añadir; `test_servicios.py` está en 499.
- Servidor de producción, clave de Resend con dominio verificado y nombre público del portal.
- Para la Fase 6: limitar el tamaño total de la subida en el servidor web y que el usuario de la base pueda crear la extensión `unaccent`.
