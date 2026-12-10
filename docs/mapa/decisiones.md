# Decisiones

Una entrada por decisión: **fecha — qué — por qué**.

## Del dueño (22/11/2026)
- 2026-11-22 — Sin sobreingeniería, ni más ni menos — requisito central del proyecto.
- 2026-11-22 — Máximo 600 líneas por archivo, con aviso desde 500 — es un tope; no se rellenan archivos.
- 2026-11-22 — `frontend-design` autorizada y estética azul y blanca de la UCI — el dueño retiró la prohibición y la identidad neutral tras ver la primera versión.
- 2026-11-22 — Logo oficial de la UCI, solo Lato como en uci.cu y cada sección a pantalla completa con ajuste al desplazar — pedido del dueño.
- 2026-11-22 — Django con PostgreSQL y Docker — menos código propio y portable, con servidor aún sin decidir.
- 2026-11-22 — Banco único con filtro por institución; investigador asignado por un admin a una institución.
- 2026-11-22 — Cuenta con correo verificado para proponer; el público ve solo lo aprobado.
- 2026-11-22 — Nombre del autor visible con opción anónima; correo nunca público.
- 2026-11-22 — Fusión con una propuesta principal y las demás enlazadas.
- 2026-11-22 — Avisos por correo más una sola página "Mis propuestas" — hace falta para corregir las devueltas.
- 2026-11-22 — Seguimiento por estado manual: disponible, en desarrollo, resuelto.
- 2026-11-22 — Git local con respaldo verificado en `D:\Respaldos\Banco-de-problemas\`.
- 2026-11-22 — Portal y panel rediseñados con la identidad de la UCI, panel siempre claro y en lenguaje sencillo; en móvil el ajuste al desplazar es suave para poder leer secciones altas — pedido del dueño.
- 2026-11-22 — Investigadores y admins pueden aprobar sus propias propuestas; el investigador, solo en su institución — decisión expresa del dueño.
- 2026-11-22 — Subagentes prohibidos, también los que abren `/code-review` y `/security-review`; Claude revisa el diff en la sesión principal — un subagente gastó unos 100 000 tokens y era la segunda vez. Bloqueado en `.claude/settings.json`.
- 2026-11-22 — En desarrollo, sin Docker: el PostgreSQL 17.6 ya instalado, con datos propios en `datos/postgres/data` y puerto 54318; Docker solo para producción (Fase 6) — Docker Desktop pone lenta la laptop y guarda sus datos en C:. Se arranca con `npm run dev`. Antes de la Fase 6, decidir si producción usa 17 o 18.

- 2026-11-22 — Correo por Resend, no Gmail — el dueño usará su clave de Resend; entra por SMTP (`smtp.resend.com`, usuario `resend`) con las mismas variables `EMAIL_*`, sin dependencia nueva. Resend exige un dominio verificado para enviar a cualquier destinatario.
- 2026-11-23 — Se mantienen plantillas de Django, CSS propio y htmx tras valorar React y Next — el dueño lo confirmó: el portal es de formularios, listas y permisos, y una API añadiría código y superficie sin resolver ningún problema real.

## Del dueño (09/12/2026)
- 2026-12-09 — Rediseño visual (5b) aprobado.
- 2026-12-09 — Rol web master global, con todo lo de un admin, que reparte las propuestas; el reparto es obligatorio y a investigadores de la misma institución o a admins — sustituye la cola abierta por institución.
- 2026-12-09 — Problemas divididos en partes que se solicitan para una tesis: una tesis por parte, la acepta un revisor y se publica nombre, título y nivel.
- 2026-12-09 — El autor puede sugerir partes y quien revisa decide; publicar exige al menos una; el nivel pasa a la parte.
- 2026-12-09 — El estado en desarrollo y resuelto se calcula desde las partes — sustituye el seguimiento manual del 2026-11-22.
- 2026-12-09 — Historial de git nuevo en esta copia, que llegó sin él.
- 2026-12-09 — Commits por hitos o módulos, también del trabajo ya hecho — el dueño los necesita para justificar su trabajo. Los del trabajo previo van antes de programar la 5c, para no mezclarlos, y con la fecha real en que se hagan.
- 2026-12-09 — La 5c se hace con Sonnet 5.5 y advisor Opus 5.5.
- 2026-12-09 — Los mensajes de Django van en una campana de la cabecera y no sobre la página; error y advertencia abren el panel solos. Sin historial guardado: duran lo que la página.
- 2026-12-09 — Pie compacto de una fila (marca y enlaces), a partir de un ejemplo del dueño; los enlaces de cuenta quedan solo en la cabecera.
- 2026-12-09 — El administrador es el web master: no hay rol nuevo; reparte y sigue viendo y decidiendo todo — sustituye al rol web master aparte de la primera línea de este día.
- 2026-12-09 — El admin debe ver fecha y hora de cada paso (envío, asignación, entrega de la revisión y lo demás) — lo necesita para gestionar los tiempos. El rol se sigue llamando «Administrador».
- 2026-12-09 — La 5c va en dos entregas (reparto e historial primero; partes y tesis después), con contadores en la campana, plazo de revisión de 15 días, aviso al asignar la propia propuesta, tutor, constancia de la solución y primera parte ya rellenada — mejoras propuestas por Claude y aceptadas por el dueño.
- 2026-12-09 — Commits firmados como Devpoh y sin coautoría de Claude; «hitos» son los Milestones de GitHub. Se rehízo el historial ya subido en un repositorio recreado por el dueño.
- 2026-12-09 — El reparto guarda un campo `asignado` aparte de `responsable` (quien aprobó) y un modelo `Evento` solo de añadir; el envío no se duplica ahí, es `creado`.
- Detalle y puntos provisionales: sección «Fase 5c» del plan maestro.

## Técnicas
- 2026-12-10 — Módulo 1 (partes): `Problema.nivel` desaparece (migración 0007; al deshacer, el nivel vuelve desde la primera parte). Publicar exige al menos una parte y todas con nivel, comprobado con lo guardado dentro del bloqueo: si falla, la edición entera se deshace.
- 2026-12-10 — Provisional, pendiente del dueño: el autor sugiere partes solo al proponer; al corregir no las ve (desde que se revisan son de quien revisa). Máximo 20 partes y 3 filas en blanco por pantalla; una fila sin tocar no es una parte, así que la primera (con el título del problema) solo se crea si quien revisa le pone nivel o la cambia. Una parte con tesis no se borra.
- 2026-11-22 — Quien propone elige institución y proyecto opcional; nivel y temáticas las pone el revisor al aprobar — flujo.py ya exige ambos para publicar y un autor novato no sabe clasificar.
- 2026-11-22 — `descargar_adjunto` vive en `vistas_publicas.py` — sirve a autor, revisores y público con una sola regla (`puede_ver`); no hace falta un cuarto archivo de vistas.
- 2026-11-22 — Un problema sin permiso responde 404 y uno visible pero no corregible, 403 — no se revela qué propuestas existen.
- 2026-11-22 — Los avisos de propuesta recibida y corregida van solo al autor; no hay aviso a revisores — la cola de la Fase 4 es su herramienta y el plan no pide más. Provisional, pendiente del dueño.
- 2026-11-22 — Solo se fusionan propuestas de la misma institución, en una principal pendiente o publicada, y lo que colgaba de la fusionada pasa a la nueva principal — evita cadenas y que un revisor toque otra institución; por eso una principal con unidas no cambia de institución al corregirse. Confirmada por el dueño (2026-11-23).
- 2026-11-22 — Los autores fusionados reciben aviso cuando la principal se publica, cambia de seguimiento o se rechaza, sin ver su título ni su motivo — conservan seguimiento sin revelar una propuesta privada ajena. Confirmada por el dueño (2026-11-23).
- 2026-11-22 — El revisor no cambia institución ni anonimato; `responsable` es quien aprobó — son decisiones del autor, que puede cambiarlas al corregir, y queda constancia de quién publicó. Confirmada por el dueño (2026-11-23).
- 2026-11-23 — Una propuesta anónima también oculta su autor al revisor — para decidir no hace falta saber quién la envió y así se evita el sesgo; el panel de administración sí muestra el autor. Confirmada por el dueño (2026-11-23).
- 2026-11-23 — Correo con límite de 10 s y, si el servidor no responde, no se insiste con los demás autores de ese aviso — se envía dentro de la petición y Celery no entra en el stack; el fallo queda registrado y la decisión no se revierte.
- 2026-11-23 — La lista de fusión muestra hasta 50 candidatas con búsqueda por título y valida contra todas — con miles de propuestas la ficha pesaría demasiado.
- 2026-11-23 — Temáticas y proyectos los crea solo un admin en el panel; el investigador clasifica con los existentes — evita duplicados. Confirmada por el dueño (2026-11-23).
- 2026-11-23 — Rechazar y fusionar piden una casilla de confirmación en el servidor, sin diálogos de JavaScript — son irreversibles y la página debe funcionar sin JS.
- 2026-11-22 — Los servicios de revisión van en `servicios_revision.py`, con su test y en la lista del sabotaje — `test_servicios.py` pasaría de 600 líneas y el sabotaje solo corre `test_<módulo>.py`.
- 2026-11-22 — Pendiente para la Fase 6: limitar el tamaño total de la subida en el servidor web (Gunicorn o proxy) — Django solo comprueba los 10 MB por archivo después de recibirlo; un envío enorme ocuparía disco temporal antes de rechazarse.
- 2026-11-22 — Correo con `MAILERS` de Django 6.1 — los ajustes `EMAIL_*` están deprecados y daban avisos en cada test.
- 2026-11-22 — Sistema de trabajo copiado de Wally sin `vigilaContexto`, relevo ni orquestado — coste sin beneficio en un proyecto de este tamaño.
- 2026-11-22 — `revisar-cambios` eliminada — la revisión se hace leyendo el diff en la sesión principal.
- 2026-11-22 — Sabotaje por niveles — con base de datos en cada paso sería demasiado lento.
- 2026-11-22 — htmx 2 y no 4 — la 4 acaba de salir y la 2 sigue soportada.
- 2026-11-22 — PostgreSQL 18 y no 19 — la 19 salió hace días.
- 2026-11-22 — `Rol` en `cuentas/roles.py`, sin Django — `permisos.py` lo necesita y debe seguir puro.
- 2026-11-22 — Problemas en solo lectura en el panel — editarlos allí se saltaría `flujo` y `servicios`.
- 2026-11-22 — Los adjuntos de un problema público son públicos, con la misma regla `puede_ver` — el plan solo protege los de propuestas no aprobadas.
- 2026-11-22 — Autores, temáticas, proyectos e instituciones en uso no se borran (`PROTECT`) — conservan crédito y clasificación; una cuenta con propuestas se desactiva.
- 2026-11-23 — Búsqueda del catálogo con texto completo de PostgreSQL (`spanish` + `unaccent`) calculado al vuelo, sin columna ni índice GIN — `unaccent` no es inmutable y no se indexa directo; con cientos o miles de problemas públicos basta. Si crece: columna `busqueda` + GIN. Pesos: título > palabras clave > entidad y descripción > justificación. La extensión `unaccent` la crea la migración `0003`, así que el usuario de la base debe poder crearla (en PostgreSQL 13+ es de confianza para el dueño de la base).
- 2026-11-23 — El detalle público existe solo para estados públicos: lo demás da 404 a todos, también al autor y a los revisores — ellos tienen Mis propuestas y la mesa de revisión; así una URL pública nunca revela una propuesta privada. Provisional, pendiente del dueño.
- 2026-11-23 — El detalle acredita al autor y a los de las propuestas fusionadas en él, salvo quien pidió anonimato; si nadie queda, «Autoría reservada» — es el crédito que promete el plan a cada autor fusionado. Provisional, pendiente del dueño.
- 2026-11-23 — El catálogo se ordena por `actualizado` (lo recién publicado o con seguimiento nuevo, primero) y no hay fecha de publicación propia — un campo más no se justifica todavía; con texto, por relevancia.
- 2026-11-23 — Los filtros solo ofrecen instituciones, temáticas y proyectos con algún problema público, y un valor inválido en la URL se ignora — un filtro que no lleva a nada es ruido, y un enlace viejo no debe dar error.
- 2026-11-23 — Presupuesto de `verificar` completo sube de 90 a 120 s — con la Fase 5 hay más de 550 tests de ~0,1 s y ya pasaba de 90 s; paralelizar pytest añadiría una dependencia. Provisional, pendiente del dueño.
- 2026-11-23 — Rediseño visual completo, en Django + htmx y sin React — el dueño pidió un aspecto moderno («limpia y moderna»); el problema era de diseño, no de plantillas, y React exigiría API y reescribir todo. Sustituye a la decisión del 2026-11-22 de solo Lato y secciones a pantalla completa: ahora Plus Jakarta Sans, sin scroll por saltos, esquinas amplias y sombras suaves.
- 2026-11-23 — Iconos de Lucide (ISC) en un sprite propio (`static/img/iconos.svg`, solo los usados) y no SVG dibujados a mano ni CDN — el dueño pidió una biblioteca; el sprite se regenera con `scripts/iconos.mjs` a partir de `npm pack lucide-static`.
- 2026-11-23 — htmx 2.0.11 en `static/vendor/` (de `npm pack`, que verifica la integridad contra el registro; sha384 `2OatzQy1H+Zd/IIrjr1TcuDGqLXeHhbooAyJY1KdQMKnr4LZ22k31GBLdYKHmVjg`) con `includeIndicatorStyles` y `allowEval` apagados, para una CSP sin `unsafe-inline` ni `unsafe-eval`. El servidor devuelve siempre la página entera y htmx recorta `#resultados` con `hx-select`: sin plantilla parcial ni rama `HX-Request`, y sin JavaScript el formulario funciona igual.
- 2026-12-09 — El dueño autoriza a Claude a integrar en `main` los PR cuando `verificar` esté en verde, y se protege `main` contra force-push y borrado (sin exigir PR ni comprobaciones: no hay CI aún). Los hitos e incidencias se siguen cerrando solo con su aprobación.
- 2026-12-09 — La segunda entrega de la 5c se reparte en cinco módulos (partes, solicitudes de tesis, resolución y estado automático, documentos de apoyo, catálogo y ficha), cada uno con su hito, su incidencia y sus commits — el dueño pidió que el trabajo se vea módulo a módulo y no en un solo hito.
- 2026-12-09 — El dueño pide que quien revisa y el admin adjunten documentos a los problemas, además del autor, para que quien estudie un problema empiece con información. Un documento subido por quien revisa solo lo quita quien revisa, no el autor al corregir. Provisional, pendiente del dueño.
- 2026-12-09 — Un publicado sin asignado (o con el asignado inactivo) lo decide el admin, y sus solicitudes de tesis salen en su bandeja de solicitudes — la migración 0005 dejó lo publicado a cargo de quien lo aprobó y `puede_revisar` ya deja al admin decidirlo todo. Provisional, pendiente del dueño.
- 2026-12-10 — Provisional, pendiente del dueño: una parte con cualquier solicitud (también rechazada) no se borra, para conservar la historia; el error sale con nombre desde `flujo.validar_borrado_parte` y no como `ProtectedError`. Quien se queda con una parte libre y solo rechazadas puede volver a solicitarla; dos pendientes de la misma persona en una parte no caben (restricción de la base).
- 2026-12-10 — Provisional, pendiente del dueño: al aceptar una tesis la parte pasa a «en desarrollo» (si no, otra persona podría pedirla) y se rechazan, con su aviso, las demás solicitudes pendientes de esa parte. El estado del problema no cambia aquí: lo calcula solo el módulo 3, y hasta entonces sigue el seguimiento manual. Pedir una parte no avisa a quien revisa; lo ve en su bandeja y en la campana (paso siguiente).
- 2026-12-10 — Provisional, pendiente del dueño: de una tesis aceptada lo público es el nombre de quien la hace (más el segundo nombre si es dúo), el título de la tesis y el nivel de la parte. El tutor no se publica, y el correo nunca; el tutor solo lo ven quien revisa y la propia persona en «Mis propuestas». Las solicitudes pendientes o rechazadas tampoco son públicas.
- 2026-12-10 — Módulo 3, paso A. Supera la decisión de ese día según la cual el estado del problema no cambiaba al aceptar una tesis. El estado de un problema publicado se calcula solo desde sus partes (`flujo.estado_por_partes`): disponible con todas libres, resuelto con todas resueltas, en desarrollo en cualquier otro caso. `servicios_estado.recalcular` lo aplica tras cada cambio de partes (aceptar una tesis y editar las partes de lo publicado; liberar y resolver en el paso B), pasa por `validar_transicion`, y si no hay cambio no guarda, anota ni avisa. Lo pendiente, devuelto, rechazado o fusionado no se toca: sus partes son sugerencias. El cambio manual de seguimiento (vista, URL, servicio y botones) desaparece; `Evento.Tipo.SEGUIMIENTO` se conserva porque ya hay historial con ese tipo y ahora anota el cambio automático.
- 2026-12-10 — Provisional, pendiente del dueño: un cambio automático de estado se anota como «Seguimiento» con quien lo provocó. Si lo causa aceptar una tesis, el autor recibe el aviso del nuevo estado, como antes con el cambio manual; si lo causa quien revisa al añadir o borrar partes, no hay correo, porque el autor no ve las partes.
- 2026-12-10 — Módulo 3, paso B. Provisional, pendiente del dueño: liberar y resolver solo valen para una parte «en desarrollo» de un problema publicado, también si es heredada y sin solicitud. Liberar pasa la solicitud aceptada a un estado nuevo, «liberada» (ni «rechazada», que avisaría y mentiría, ni «aceptada», que bloquearía a la siguiente persona y mantendría la tesis en público). Año y referencia viven en la parte, no en la solicitud, para poder resolver una heredada; la base exige que solo una parte resuelta los tenga. El año va de 1990 al actual (`MIN_ANIO_TESIS`) y la referencia es obligatoria, de hasta 300 caracteres. Quien pierde la parte al liberarla no recibe correo (el plan no lo pide); el autor sí, si el estado del problema cambia. La referencia se guarda como texto: cuando el catálogo la muestre solo será enlace si empieza por `http://` o `https://`.
- 2026-12-10 — Módulo 3, paso B2. Provisional, pendiente del dueño: `resolver` admite además una parte ya resuelta **sin** constancia (la heredada, «tesis sin registrar») para completarle año y referencia; una constancia ya guardada no se sobrescribe desde la pantalla, así que un dato mal tecleado no se corrige todavía. No se registra quién hizo una tesis heredada (haría falta una solicitud sin cuenta). Liberar pide una casilla de confirmación porque no se deshace. La pantalla de solicitudes de un problema pasa a llamarse «Partes y tesis», porque ahora también cierra partes. La referencia es enlace solo si empieza por `http://` o `https://` (`validadores.es_enlace`).
