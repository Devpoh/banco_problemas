# Plan: Banco de Problemas

## Contexto

La UCI (y después otras instituciones) no tiene un lugar ordenado donde registrar los problemas que pueden resolverse con tesis de pregrado, maestría o doctorado. Este sistema web permite que la comunidad proponga problemas, que los investigadores los validen, corrijan, fusionen y clasifiquen, y que cualquiera consulte los aprobados y su estado.

La carpeta está vacía. Reglas del dueño: **sin sobreingeniería, ni más ni menos de lo necesario**, máximo 600 líneas por archivo, buenas prácticas actuales y **`frontend-design` prohibida**.

## Tecnologías

| Parte | Elección | Por qué |
|---|---|---|
| Backend | Python 3.13 + **Django 6.1**, pasando a 6.2 LTS (abril 2027) | Trae login, permisos, formularios, admin y CSP. Es lo que menos código propio exige |
| Base de datos | **PostgreSQL 18** | Búsqueda en español sin servicios extra. La 19 salió hace días, se deja madurar |
| Frontend | **Plantillas Django + CSS propio + htmx 2** | Sin SPA ni build de Node. htmx solo para filtrar el catálogo sin recargar |
| Recursos | Fuentes y htmx **dentro del proyecto**, sin CDN | Carga aunque haya restricciones desde Cuba y permite una CSP estricta |
| Cuentas | **django-allauth** | Registro, verificación de correo, recuperación de contraseña y límite de intentos ya resueltos |
| Correo | SMTP por variables de entorno (Gmail con contraseña de aplicación) | Se cambia de proveedor sin tocar código |
| Calidad | pytest + pytest-django, Ruff, mypy + django-stubs, autosabotaje | Ver "Estrategia de pruebas" |
| Producción | Docker Compose (web con Gunicorn + WhiteNoise, y db) | Portable a la UCI o a un VPS, porque el servidor aún no está decidido |

No se usa: React/Next, API REST, Celery, Redis, Elasticsearch ni microservicios. Nada de esto hace falta para los requisitos.

Antes de fijar versiones, la Fase 1 comprueba que django-allauth soporta Django 6.1. Si no, se usa Django 5.2 LTS.

## Requisitos decididos

- **Instituciones:** portal único con filtro. Quien no pertenezca a ninguna usa "Comunidad general".
- **Roles:** miembro, investigador (asignado por un admin a una institución, revisa solo esa) y admin.
- **Proponer:** cuenta con correo verificado.
- **Público:** ve solo problemas aprobados. El autor aparece con su nombre, salvo que elija anonimato. El correo nunca es público.
- **Atributos:** título, descripción, justificación e impacto, palabras clave, entidad beneficiaria, nivel, institución, varias temáticas, un proyecto opcional y adjuntos opcionales.
- **Adjuntos:** PDF, DOCX, PNG o JPG, máximo 3 por problema y 10 MB cada uno, validando el contenido real.
- **Revisión:** editar, aprobar, devolver al autor, rechazar con motivo y fusionar.
- **Fusión:** una propuesta principal, las demás quedan cerradas y enlazadas. Cada autor conserva crédito y seguimiento.
- **Avisos:** correo con enlace + una sola página pequeña "Mis propuestas" (estado, motivo y corregir si fue devuelta).

### Estados

```text
pendiente -> disponible | devuelta | rechazada | fusionada
devuelta  -> pendiente  (el autor corrige)
disponible <-> en_desarrollo -> resuelto
resuelto  -> en_desarrollo  (corrección)
```

Públicos: `disponible`, `en_desarrollo`, `resuelto`. Aprobar exige nivel y al menos una temática. Rechazar y devolver exigen motivo.

## Estructura

```text
manage.py, pyproject.toml, requirements*.txt, Dockerfile, compose.yml, .env.example
config/                 settings, urls, wsgi
banco/cuentas/          Usuario, Institucion, roles
banco/problemas/
  models.py             Problema, Tematica, Proyecto, Adjunto
  flujo.py              estados y transiciones (puro, sin BD)
  permisos.py           quién puede qué (puro, sin BD)
  validadores.py        adjuntos y reglas de datos
  servicios.py          aprobar, devolver, rechazar, fusionar (transacciones)
  consultas.py          catálogo, búsqueda y colas
  formularios.py, correos.py, admin.py, urls.py
  vistas_publicas.py, vistas_autor.py, vistas_revision.py
templates/, static/, pruebas/, scripts/, docs/mapa/, .claude/
```

## Tu configuración de Wally: veredicto

**Es buena y la mayor parte no es humo.** El formato de sus hooks coincide con la documentación oficial actual. Se copia con `Copy-Item` y solo se cambian nombres, rutas y constantes. Wally no se modifica.

**Se copia:**
- Hooks: `limiteLineas`, `soloEnProyecto`, `alEmpezar`, `alTerminar`.
- Scripts de los que dependen, con sus tests: `guardian`, `utilidadesArchivos` (aviso a 500), `rutasPermitidas`, `resumenInicio`, `verificar`, `cerrar`, `limpiar`, `sabotaje`, `sabotaje_motor`, `sabotaje_cobertura`. Sin ellos los hooks fallan.
- Skills: `cerrar-paso`, `cerrar-fase`, `sabotear`, `revisar-mapa`.
- Rules: `mapas`, `pruebas`, `entorno-local`.
- Permisos de `settings.json`, añadiendo `manage.py` y `docker compose`.
- Red de mapas (`docs/mapa/` y un `CLAUDE.md` por app), `estado.md`, `decisiones.md`, `trampas.md`.
- Memorias: todo en D, modo automático, modelo por fase.

**No se copia:**
- `vigilaContexto` y `contexto`: se ejecutan en cada herramienta y Claude Code ya compacta solo.
- Modos relevo y orquestado: coste de coordinación que un proyecto de este tamaño no justifica.
- `revisar-cambios`: la revisión la hace Claude leyendo el diff en la sesión principal. `/code-review` y `/security-review` quedan bloqueadas porque abren subagentes.
- `pulir`, `diseno-wally`, `sabotaje_js`, `publicar`: son específicos de Wally.
- `settings.local.json`: es de esa máquina. Se crea uno nuevo solo con memoria y temporales en D:.

**Se añade:**
- `.claude/rules/django.md` y `.claude/rules/frontend.md`, con `paths`.
- Skill `diseno-banco`: identidad neutral propia, accesibilidad AA y responsive.
- Bloqueo real de `frontend-design`: `permissions.deny` para `Skill(frontend-design)` y `Skill(frontend-design:frontend-design)`, más plugin y skill apagados como en Wally.
- En `CLAUDE.md` (menos de 150 líneas), una sección "qué herramienta usar y cuándo": CLAUDE.md, rules, skills y hooks. Subagentes prohibidos.

## Estrategia de pruebas

Solo la lógica crítica **no cubre todo**. El rigor de Wally se mantiene con tres niveles:

1. **Cada paso, en segundos:** sabotaje con **0 vivos** en `flujo.py`, `permisos.py` y `validadores.py`, que son puros y no arrancan base de datos.
2. **Cada fase:** sabotaje con **0 vivos** en `servicios.py`, `consultas.py`, `formularios.py` y `correos.py`, solo sobre lo cambiado, con 3 hilos, tests dirigidos y base de datos de prueba reutilizada por hilo.
3. **Lo que no se puede sabotear** (vistas finas, plantillas, settings): matriz de tests rol × URL, test de que nada privado aparece en el catálogo, `check --deploy` y recorrido real en navegador al cerrar cada fase.

Quedan fuera del sabotaje solo migraciones, settings y declaraciones sin lógica.

## Fases

Al cerrar cada una se ejecuta `/cerrar-fase`, se hace respaldo verificado en `D:\Respaldos\Banco-de-problemas\` y se espera tu visto bueno.

0. **Laboratorio:** `git init`, copia y adaptación de `.claude`, scripts, `CLAUDE.md` y mapas.
1. **Base:** Django, PostgreSQL en Docker, usuario propio, instituciones, roles, allauth y base visual.
2. **Núcleo:** modelos, migraciones, `flujo`, `permisos`, `validadores`.
3. **Proponer:** formulario, adjuntos, "Mis propuestas", correos.
4. **Revisar:** cola por institución, edición, aprobar, devolver, rechazar, fusionar, seguimiento, temáticas y proyectos.
5. **Catálogo público:** búsqueda en español, filtros, detalle y pulido visual.
6. **Producción:** Docker final, CSP, cabeceras, respaldo de base de datos, revisión de seguridad en la sesión principal y guía de despliegue.

## Fase 5c: reparto de propuestas y desglose en partes

Pedida por el dueño el 2026-12-09. Va antes de la Fase 6. Donde contradiga lo anterior, manda esta sección.
Lo marcado *(provisional)* lo propuso Claude y el dueño aún no lo confirmó.

### Reparto
- **No hay rol nuevo: el administrador es el web master.** Reparte, y sigue viendo y decidiendo todo.
- El reparto es obligatorio: toda propuesta entra sin asignar. El investigador solo ve y decide las que le asignan.
- Se asigna a **una** persona: investigador de la institución del problema, u otro admin (o él mismo).
- *(provisional)* Se puede reasignar en cualquier momento.
- *(provisional)* Una devuelta corregida vuelve a quien la tenía, salvo que cambie de institución.
- *(provisional)* El asignado conserva el problema publicado: lo edita y atiende sus solicitudes.
- *(provisional)* El asignado puede fusionar en cualquier publicado de su institución o en otra propuesta suya.
- *(provisional)* Correo al revisor cuando se le asigna una propuesta.

### Historial y tiempos (importante para el dueño)
- Cada paso queda registrado con **fecha, hora y persona**: enviada, asignada o reasignada (a quién),
  devuelta, corregida, aprobada, rechazada, fusionada, tesis solicitada, aceptada o rechazada, y parte
  liberada o resuelta.
- El admin ve en la lista cuándo se envió, cuándo se asignó y cuándo se entregó la revisión, con el tiempo
  que lleva o que tardó; y en cada expediente, el historial completo.
- El historial no se edita ni se borra. Hora de La Habana (`TIME_ZONE`).
- *(provisional)* Solo lo ve el admin. Lo anterior a esta fase solo tiene la fecha de envío.

### Partes
- Cada problema se divide en partes: título, descripción, nivel y estado (libre, en desarrollo, resuelta).
- El autor puede sugerir partes al proponer (opcional); quien revisa las corrige, borra o añade.
- Aprobar exige al menos una parte, cada una con su nivel, y al menos una temática.
- El nivel pasa del problema a la parte. El catálogo muestra el problema en cada nivel de sus partes.
- La migración convierte cada problema con nivel en un problema de una parte, con el estado que tenía.
- *(provisional)* Una parte heredada en desarrollo o resuelta se muestra como «tesis sin registrar», y quien
  revisa puede completarla después.
- *(provisional)* Al fusionar, las partes sugeridas se quedan en la propuesta cerrada; quien revisa copia a
  mano en la principal las que sirvan.

### Solicitudes de tesis
- Una cuenta con correo verificado solicita una parte libre con el título de su tesis y, si es en dúo, el
  segundo nombre. Quien tiene asignado el problema (o un admin) acepta o rechaza.
- Solo una tesis por parte. *(provisional)* Al aceptar una, las demás solicitudes de esa parte se rechazan.
- Quien revisa puede liberar una parte abandonada o marcarla resuelta.
- Público: nombre, título de tesis y nivel. Nunca el correo.
- El estado del problema es automático y desaparece el cambio manual: **disponible** con todas las partes
  libres, **resuelto** con todas resueltas, **en desarrollo** en cualquier otro caso.
- *(provisional)* Correo a quien solicita al aceptar o rechazar. Sus solicitudes se ven en "Mis propuestas".

### Mejoras aprobadas (2026-12-09)
- **Dos entregas.** Primera: reparto, historial, contadores y plazo; el dueño la prueba. Segunda: partes y tesis.
- La campana cuenta lo pendiente: «sin asignar» para el admin y «por revisar» para quien tiene asignaciones.
- **Plazo de 15 días.** Una pendiente que lo pase se marca «atrasada». *(provisional)* Cuenta desde que entró
  a pendiente (envío o corrección), así incluye lo que tarde el admin en repartir.
- Aviso al asignar a alguien su propia propuesta: se pide confirmarlo. *(provisional)* También si es anónima,
  aunque así el admin sepa quién la envió.
- La solicitud de tesis pide **tutor**.
- Al marcar una parte resuelta se guarda el **año** y un **enlace o referencia** a la tesis.
- La primera parte de un problema aparece ya rellenada con su título.

### Documentos de apoyo (pedido por el dueño, 2026-12-09)
- Quien propone, quien revisa y el admin pueden adjuntar documentos a un problema, para que quien lo
  estudie para una tesis tenga ya información con la que empezar.
- El autor ya adjunta al proponer y al corregir; se añade que quien revisa y el admin adjunten y quiten,
  también en lo ya publicado.
- *(provisional)* Un documento subido por quien revisa solo lo quita quien revisa: el autor, al corregir,
  solo quita los suyos.
- Mismas validaciones que hoy (contenido real, 10 MB, cantidad) y mismo acceso: solo por la vista con
  permiso; los de un problema público son públicos.

**Sin asignado en un publicado** *(provisional)*: lo decide el admin; sus solicitudes de tesis aparecen en
su bandeja de solicitudes.

### Módulos de la segunda entrega
Cada módulo tiene su hito, su incidencia y sus commits, para que el trabajo se vea módulo a módulo.
1. **Partes del problema** (hito «Fase 5c · Partes del problema», #9): modelo, migración del nivel,
   proponer, revisar y aprobar.
2. **Solicitudes de tesis** (#12): solicitar con tutor, aceptar o rechazar, avisos y bandeja.
3. **Resolución y estado automático** (#13): liberar, resolver con año y referencia, estado calculado.
4. **Documentos de apoyo** (#14): adjuntar y quitar por quien revisa y el admin.
5. **Catálogo y ficha por partes** (#15): catálogo, ficha, datos de ejemplo, `LEEME.txt` y cierre.

### Pasos de la fase
1. Entorno de desarrollo y `verificar` en verde sobre el punto de partida (cierra de paso la 5b).
2. Permisos de reparto: el investigador solo ve y decide lo asignado.
3. Reparto: asignación, bandeja "sin asignar", aviso e historial con fecha y hora (los módulos
   siguientes le añaden sus eventos). Hechos en la primera entrega.
4. Los cinco módulos de arriba, en ese orden.

**Hecha cuando:** un admin reparte, el revisor asignado divide y aprueba, un miembro solicita una parte,
se acepta y la ficha pública lo muestra; quien revisa adjunta documentos que se ven en la ficha; y nadie
sin asignación puede ver ni decidir una propuesta ajena.

## Fase 5d: correcciones del recorrido en navegador

1. Nombre y apellidos al registrarse y en «Mi cuenta»; sin ellos no se propone ni se solicita.
2. En proponer, corregir y revisar, un aviso arriba lista los errores y lleva a cada campo.
3. Recorrido de lo que faltaba (móvil, rechazar, fusionar, liberar y panel) y corrección de lo que falle.

**Hecha cuando:** nadie nuevo aparece como «Usuario sin nombre», un error de campo se ve al volver la
página y lo que quedó sin probar está probado.

### Modelo y esfuerzo por fase

- Fase 5c (reparto y partes): Sonnet 5.5 · high con advisor Opus 5.5 (elegido por el dueño).
- Fase 1 (base): Opus 5.5 · medium.
- Fase 2 (núcleo): Opus 5.5 · high, porque fija estados y permisos.
- Fase 3 (proponer): Sonnet 5.5 · high.
- Fase 4 (revisar): Opus 5.5 · high, por la fusión y los permisos.
- Fase 5 (catálogo): Sonnet 5.5 · high.
- Fase 6 (producción): Opus 5.5 · high, por la seguridad.

## Verificación

- `node scripts/cerrar.mjs paso` y `fase` en verde, con 0 vivos.
- `manage.py check --deploy` y `makemigrations --check` sin avisos.
- Recorrido completo en navegador: registrar y verificar correo, proponer con adjunto, devolver, corregir, aprobar, buscar como anónimo, fusionar y cambiar estado.
- Comprobar que un investigador de otra institución no puede revisar, y que un anónimo no accede a propuestas ni a sus adjuntos.
- `docker compose up` desde cero levanta el sistema.

## Pendiente de ti (no bloquea el inicio)

- Servidor de producción (antes de la Fase 6).
- Cuenta Gmail con contraseña de aplicación (antes de probar correos reales en la Fase 3). Hay que comprobar que funcione desde el servidor elegido, porque sin correo nadie puede completar el registro.
- Nombre público del portal (antes del pulido visual).

## Fuentes

- [Claude Code: buenas prácticas](https://code.claude.com/docs/en/best-practices), [memoria y rules](https://code.claude.com/docs/en/memory), [hooks](https://code.claude.com/docs/en/hooks), [skills](https://code.claude.com/docs/en/skills), [permisos](https://code.claude.com/docs/en/permissions), [settings](https://code.claude.com/docs/en/settings)
- [Django: versiones](https://www.djangoproject.com/download/), [Django 6.1](https://docs.djangoproject.com/en/6.1/releases/6.1/)
- [PostgreSQL: versiones](https://www.postgresql.org/support/versioning/)
- [htmx 4 y soporte de htmx 2](https://four.htmx.org/announcements/2026-08-28-htmx-4.0.0-is-released)
- [django-allauth: notas de versión](https://docs.allauth.org/en/dev/release-notes/2025.html)
