# Arquitectura

Secciones: Carpetas · Modelo de datos · Dependencias

Una sola aplicación Django, renderizada en servidor, con PostgreSQL. Cada app de `banco/` tiene su
`CLAUDE.md` con el mapa de sus archivos.

## Carpetas
- `manage.py` — comandos de Django; en local activa `DJANGO_DEBUG`
- `requirements.txt` — dependencias de ejecución con versión exacta
- `config/__init__.py` — marca el paquete
- `config/settings.py` — configuración; único lector de variables de entorno
- `config/settings_pruebas.py` — settings para pytest y mypy, que no pasan por `manage.py`
- `config/urls.py` — rutas del proyecto
- `config/wsgi.py` — entrada para Gunicorn
- `banco/__init__.py` — marca el paquete
- `banco/cuentas/CLAUDE.md` — mapa de cuentas: Usuario, Institucion y roles
- `banco/problemas/CLAUDE.md` — mapa de problemas: estados, permisos, adjuntos y modelos
- `templates/base.html` — estructura común: cabecera con la campana de notificaciones, contenido y pie compacto (`block pie`, que una pantalla puede vaciar) [mensajes, avisos, footer]
- `templates/inicio.html` — portada: héroe, perfiles, niveles que enlazan al catálogo y recorrido
- `templates/allauth/layouts/base.html` — pantallas de cuenta con panel azul y formulario, sin pie, a pantalla completa [login, registro, sesión]
- `templates/cuentas/nombre.html` — «Mi nombre», con el aspecto de las pantallas de cuenta [perfil, apellidos]
- `templates/admin/base_site.html` — cabecera, estilos y menú del panel, siempre en tema claro
- `templates/admin/index.html` — portada del panel con cada sección explicada [dashboard]
- `templates/admin/panel_menu.html` — menú lateral del panel; añadir aquí cada sección nueva
- `templates/admin/panel_fila.html` — fila de sección de la portada del panel
- `templates/admin/panel_ayuda.html` — explicación corta de cada sección del panel
- `templates/admin/change_list.html` — título claro y ayuda en las listas del panel
- `templates/admin/change_form.html` — ayuda en los formularios del panel
- `templates/admin/delete_confirmation.html` — explica en español por qué algo en uso no se puede borrar [borrar, eliminar]
- `templates/problemas/formulario.html` — proponer y corregir una propuesta [formulario]
- `templates/problemas/mis_propuestas.html` — lista del autor con estado, motivo y corregir [seguimiento]
- `templates/problemas/cola.html` — bandejas y lista de propuestas para revisar [cola, revisión]
- `templates/problemas/revisar.html` — expediente editable con su columna de decisión [aprobar, fusionar]
- `templates/problemas/catalogo.html` — buscador, filtros y lista pública con htmx [catálogo, búsqueda]
- `templates/problemas/detalle.html` — ficha pública de un problema aprobado [detalle]
- `templates/problemas/_estado.html` — etiqueta de estado con forma y texto
- `templates/problemas/solicitar.html` — formulario para pedir una parte con el título de la tesis y el tutor [solicitudes, tesis]
- `templates/problemas/solicitudes.html` — solicitudes de cada parte de un problema, con aceptar y rechazar, para quien revisa [solicitudes]
- `templates/problemas/_estado_parte.html` — etiqueta de estado de una parte (libre, en desarrollo, resuelta) [partes]
- `templates/problemas/_constancia.html` — año y referencia de una parte resuelta, en la ficha y en «Partes y tesis»; enlaza solo si es web [resolución]
- `templates/problemas/_estado_solicitud.html` — etiqueta de estado de una solicitud (pendiente, aceptada, rechazada) [solicitudes]
- `templates/problemas/_partes_formset.html` — filas de partes dentro de un formulario: sugeridas al proponer, fijadas al revisar [partes]
- `static/favicon.svg` — icono del portal
- `static/css/tokens.css` — colores UCI, fuentes y espacios del lenguaje visual
- `static/css/base.css` — cabecera, pie, botones, formularios, foco y responsive
- `static/css/inicio.css` — estilos de la portada
- `static/css/cuenta.css` — estilos de entrar, registro y demás pantallas de cuenta; los márgenes verticales se adaptan al alto de la ventana
- `static/css/problemas.css` — formulario de proponer, etiquetas de estado y Mis propuestas
- `static/css/revision.css` — cola densa, expediente y columna de decisión
- `static/css/catalogo.css` — filtros, lista de resultados y ficha pública
- `static/css/admin.css` — identidad UCI, menú y portada del panel de Django
- `static/img/logo-uci.png` — logo oficial de la UCI, en blanco para fondo azul
- `static/fuentes/` — Plus Jakarta Sans variable (latin), autoalojada con su licencia OFL (externo)
- `static/img/iconos.svg` — sprite de iconos Lucide; se regenera con `scripts/iconos.mjs`, no se edita a mano
- `static/img/LICENCIA-lucide.txt` — licencia ISC de Lucide
- `templates/_icono.html` — un icono del sprite: `{% include "_icono.html" with nombre="search" %}` [icono, svg]
- `templates/_errores.html` — aviso de errores arriba en proponer, corregir y revisar; toma el foco y enlaza cada campo [errores, resumen]
- `static/vendor/htmx.min.js` — htmx 2.0.11, solo para filtrar el catálogo sin recargar (externo)
- `static/vendor/htmx-LICENSE.txt` — licencia de htmx (externo)
- `pruebas/` — tests, con una carpeta por pieza
- `scripts/` — verificación, cierre, sabotaje, guardián y limpieza
- `docs/mapa/` — esta red de mapas

## Modelo de datos (Fase 1 y 2)
- **Institucion:** nombre, siglas, activa. Incluye "Comunidad general".
- **Usuario:** correo único, rol (miembro, investigador, admin) e institución.
- **Tematica:** nombre y slug.
- **Proyecto:** nombre, descripción, temática e institución.
- **Problema:** título, descripción, justificación e impacto, palabras clave, entidad beneficiaria,
  institución, temáticas, proyecto, autor, anonimato, estado, motivo, `fusionado_en`,
  responsable (quien aprobó), asignado (quien debe revisar) y fechas.
- **Parte:** trozo de un problema que se resuelve con una tesis: título, descripción, nivel y estado
  (libre, en desarrollo, resuelta). El nivel vive solo en la parte; el problema muestra los de sus partes.
- **Evento:** historial de un problema: tipo, quién, a quién y cuándo. Solo se añade.
- **ProblemaTematica:** une problema y temática, e impide borrar una temática en uso.
- **Adjunto:** problema, archivo y nombre original.

## Dependencias permitidas
- `flujo`, `permisos` y `validadores` no importan nada de Django ORM.
- `servicios` y `consultas` usan modelos y la lógica pura.
- Las vistas llaman a `servicios`, `consultas`, `formularios` y `permisos`; nunca al revés.
- `cuentas` no importa de `problemas`.
