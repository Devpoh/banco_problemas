# Cómo se prueba

## Tres niveles
1. **Cada paso:** sabotaje con 0 vivos en `flujo`, `permisos` y `validadores`. Son puros y tardan segundos.
2. **Cada fase:** sabotaje con 0 vivos en `servicios`, `consultas`, `formularios` y `correos`, sobre lo cambiado.
3. **Lo no saboteable:** matriz rol × URL, test de que nada privado llega al catálogo, `check --deploy`
   y recorrido real en navegador.

## Dónde están
- `pruebas/scripts/test_sabotaje_motor.py` — los sabotajes se generan y aplican bien
- `pruebas/scripts/test_sabotaje_ejecucion.py` — el sabotaje corre de verdad sobre un proyecto de juguete
- `pruebas/<pieza>/test_<modulo>.py` — tests de cada módulo de `banco/<pieza>/`
- `pruebas/cuentas/test_models.py` — usuario, institución y sincronización del rol
- `pruebas/cuentas/test_acceso.py` — registro verificado y matriz rol × URL [permisos]
- `pruebas/cuentas/test_formularios_nombre.py` — nombre y apellidos obligatorios, sin correos dentro y con el largo en el borde [forms]
- `pruebas/cuentas/test_vistas.py` — matriz rol × URL de «Mi nombre», qué guarda y a dónde devuelve [permisos]
- `pruebas/problemas/test_vistas_nombre.py` — sin nombre no se propone, corrige ni solicita, ni por la vista ni por el servicio [permisos]
- `pruebas/problemas/test_flujo.py` — cada par de estados contra la tabla del plan [transiciones]
- `pruebas/problemas/test_permisos.py` — cada rol frente a cada estado e institución [matriz]
- `pruebas/problemas/test_validadores.py` — adjuntos en el borde, archivos falsos y proyecto de otra institución [DOCX]
- `pruebas/problemas/conftest.py` — manda los archivos subidos a una carpeta temporal en todos los tests de problemas
- `pruebas/problemas/ayudas.py` — constructores pequeños de usuarios, problemas y archivos que comparten los tests
- `pruebas/problemas/test_formularios.py` — campos permitidos, varios archivos y alcance de «quitar» [forms]
- `pruebas/problemas/test_formularios_errores.py` — texto, id y orden de cada error, grupos de casillas y partes que se borran [errores]
- `pruebas/problemas/test_vistas_errores.py` — cada enlace del aviso de arriba llega a un campo que existe en la página [errores]
- `pruebas/problemas/test_consultas.py` — propuestas del autor: solo las suyas, orden y consultas
- `pruebas/problemas/test_vistas_autor.py` — matriz rol × URL de proponer, Mis propuestas y corregir, y sus recorridos [permisos]
- `pruebas/test_datos_demo.py` — los datos de ejemplo cargan y sirven para probar el reparto [fixture, demo]
- `pruebas/problemas/test_servicios_reparto.py` — asignar, historial de cada paso y correo a quien revisa [reparto]
- `pruebas/problemas/test_vistas_reparto.py` — matriz rol × URL de asignar, historial solo del admin, anonimato y campana
- `pruebas/problemas/test_consultas_reparto.py` — sin asignar, destinatarios, fechas y atrasadas
- `pruebas/problemas/test_vistas_revision.py` — matriz rol × URL de la cola y las decisiones, privacidad y recorridos [permisos, revisión]
- `pruebas/problemas/test_vistas_publicas.py` — descarga de adjuntos según quién ve el problema [permisos]
- `pruebas/problemas/test_servicios.py` — proponer y corregir: lo guardado, lo rechazado sin rastro y los avisos [correos]
- `pruebas/problemas/test_servicios_revision.py` — editar, aprobar, devolver, rechazar, fusionar y seguimiento: permisos, rastro y avisos [revisión]
- `pruebas/problemas/test_correos.py` — texto y destinatarios de cada aviso, privacidad entre autores fusionados y fallos de envío [email]
- `pruebas/problemas/test_servicios_solicitudes.py` — solicitar, aceptar y rechazar una tesis: permisos, historial, avisos y una por parte [solicitudes]
- `pruebas/problemas/test_servicios_resolucion.py` — liberar y resolver una parte: permisos, historial en orden, estado del problema, heredadas y la regla de la base [resolución]
- `pruebas/problemas/test_vistas_resolucion.py` — matriz rol × URL de liberar y resolver, errores en pantalla, enlace de la referencia, Mis propuestas e historial [resolución, permisos]
- `pruebas/problemas/test_vistas_solicitudes.py` — matriz rol × URL de solicitar, ver y decidir; privacidad en el detalle y Mis propuestas, bandeja y campana [solicitudes, permisos]
- `pruebas/problemas/test_consultas_solicitudes.py` — por decidir, solicitudes de cada persona, tesis públicas, cola y campana de solicitudes [solicitudes]
- `pruebas/problemas/test_formularios_solicitudes.py` — título de tesis y tutor obligatorios, segundo nombre opcional y largos máximos [solicitudes, forms]
- `pruebas/problemas/test_servicios_estado.py` — el estado de lo publicado sale de sus partes: cada salto, sin cambio, no publicados y edición de partes [estado automático]
- `pruebas/problemas/test_servicios_partes.py` — crear, corregir y borrar partes; una con tesis no se borra y una ajena no se toca [partes]
- `pruebas/problemas/test_formularios_partes.py` — filas del formset de partes: vacías, sugeridas, borradas y el máximo [partes, forms]
- `pruebas/problemas/test_migracion_partes.py` — migraciones 0006 y 0007 con datos, también al deshacer [migración]
- `pruebas/problemas/test_modelos.py` — reglas de la base, borrados protegidos y rutas de adjuntos
- `pruebas/problemas/test_admin.py` — matriz rol × URL del panel de problemas [permisos]
- `pruebas/test_panel.py` — portada, menú de cuenta y guía del panel [interfaz, admin]
- `scripts/*.test.mjs` — tests de scripts y hooks con `node --test`

## Pendiente
- Fase 1: base de datos de prueba por hilo y `--reuse-db` para que el sabotaje con base de datos sea rápido.
