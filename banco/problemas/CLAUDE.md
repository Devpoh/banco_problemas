# Pieza: problemas

Problemas, su clasificación, sus estados y quién puede actuar sobre ellos. Puede importar de `cuentas`.

- `banco/problemas/__init__.py` — marca el paquete
- `banco/problemas/apps.py` — registro de la app
- `banco/problemas/models.py` — `Problema` (sus niveles son los de sus partes), `Parte`, `Solicitud` (tesis pedida), `Tematica`, `Proyecto`, `Adjunto`, `Evento` (historial) y reglas de la base [modelo, constraints]
- `banco/problemas/migrations/0008_solicitudes_de_tesis.py` — crea las solicitudes de tesis y los tipos de evento de tesis [solicitudes]
- `banco/problemas/migrations/0009_constancia_de_la_solucion.py` — año y referencia de la parte resuelta, solicitud «liberada» y eventos de parte [resolución]
- `banco/problemas/servicios_resolucion.py` — liberar una parte abandonada o resolverla con año y referencia; recalcula el estado [liberar, resolver]
- `banco/problemas/migrations/0010_documentos_de_revision.py` — marca los adjuntos de quien revisa y añade los eventos de documento [documentos]
- `banco/problemas/servicios_adjuntos.py` — añadir y quitar documentos de apoyo al guardar la revisión, con su historial [adjuntos, documentos]
- `banco/problemas/migrations/0006_partes.py` — crea las partes y convierte cada problema con nivel en uno de una parte [migración del nivel]
- `banco/problemas/migrations/0007_quitar_nivel_del_problema.py` — quita `Problema.nivel`; al deshacer lo restaura desde la primera parte [migración del nivel]
- `banco/problemas/servicios_partes.py` — crear, corregir y borrar partes de un problema ya bloqueado; solo se borra una libre [partes]
- `banco/problemas/servicios_estado.py` — recalcula el estado de lo publicado desde sus partes y lo anota; sustituye al seguimiento manual [estado automático]
- `banco/problemas/servicios_solicitudes.py` — solicitar una parte libre con tutor, aceptar (ocupa la parte y rechaza las demás) y rechazar [tesis, solicitudes]
- `banco/problemas/consultas_solicitudes.py` — solicitudes por decidir, las de cada persona, las de cada parte y las tesis aceptadas del público [bandeja, tesis]
- `banco/problemas/formularios_solicitudes.py` — formularios de la tesis: pedir una parte, confirmar que se libera y resolverla con año y referencia [forms, tesis]
- `banco/problemas/vistas_solicitudes.py` — solicitar una parte y, en «Partes y tesis», aceptar, rechazar, liberar y resolver; vistas finas [tesis, resolución]
- `banco/problemas/formularios_partes.py` — formset de partes (sugeridas por el autor, fijadas por quien revisa) y `filas_de` [partes, forms]
- `banco/problemas/migrations/0004_asignado_y_eventos.py` — a quién está asignado cada problema y su historial
- `banco/problemas/migrations/0005_asignar_publicados.py` — deja lo ya publicado a cargo de quien lo aprobó
- `banco/problemas/servicios_reparto.py` — el admin asigna quién revisa [reparto, web master]
- `banco/problemas/consultas_reparto.py` — sin asignar, destinatarios, historial, fechas y atrasadas [plazos]
- `banco/problemas/contexto.py` — contadores de la campana [notificaciones]
- `banco/problemas/admin.py` — gestiona temáticas y proyectos; problemas en solo lectura [panel]
- `banco/problemas/migrations/__init__.py` — marca el paquete de migraciones
- `banco/problemas/migrations/0001_initial.py` — crea las tablas de problemas
- `banco/problemas/migrations/0002_indice_estado_creado.py` — índice para la cola y el catálogo [rendimiento]
- `banco/problemas/migrations/0003_extension_unaccent.py` — activa `unaccent` para buscar sin tildes [búsqueda]
- `banco/problemas/flujo.py` — estados, transiciones, datos que exige cada cambio y `estado_por_partes`; puro [estados, aprobar]
- `banco/problemas/permisos.py` — quién propone, revisa, ve y corrige; puro [roles, acceso]
- `banco/problemas/validadores.py` — adjuntos (cantidad, tamaño, contenido real) y proyecto de la misma institución; puro [archivos, DOCX]
- `banco/problemas/servicios.py` — proponer (con partes sugeridas) y corregir con sus adjuntos y avisos [transacciones]
- `banco/problemas/servicios_revision.py` — editar (y recalcular el estado), aprobar, devolver, rechazar y fusionar [revisión, decisiones]
- `banco/problemas/correos.py` — avisos a autores de recepción, decisiones y fusiones, y a quien solicita una tesis; un fallo se registra y no revierte [email]
- `banco/problemas/formularios.py` — proponer, corregir, clasificar, motivo, fusión y filtros del catálogo [forms]
- `banco/problemas/formularios_errores.py` — reúne los errores de una pantalla, con el id de cada campo, para el aviso de arriba [errores, validación]
- `banco/problemas/consultas.py` — propuestas de un autor, bandejas, candidatas a principal, catálogo con búsqueda en español, ficha pública y créditos [queries, cola, filtros]
- `banco/problemas/vistas_autor.py` — proponer, Mis propuestas y corregir; vistas finas que llaman a servicios [autor]
- `banco/problemas/vistas_revision.py` — cola y decisiones de quien revisa; vistas finas [revisión]
- `banco/problemas/vistas_publicas.py` — catálogo, detalle público y descarga de adjuntos con `puede_ver` [descargas, catálogo]
- `banco/problemas/urls.py` — rutas de catálogo, autor, revisión y adjuntos

Un cambio de estado se valida con `flujo.validar_transicion` y se hace en `servicios.py`. Los avisos
salen con `transaction.on_commit`. Un adjunto solo se sirve por `descargar_adjunto`, nunca desde `media/`.
