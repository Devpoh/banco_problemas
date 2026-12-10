# Trampas, bugs conocidos y falsos positivos

Una entrada por trampa: **síntoma — causa — cómo se evita**. Lo que cuesta redescubrir va aquí.

## Heredadas de Wally (siguen valiendo en este PC)
- `node -p`, `node -e` o `python -c` frenados — el código en línea está denegado a propósito — usar scripts guardados.
- `jq` no está instalado — es opcional en Git Bash — para JSON, `ConvertFrom-Json` de PowerShell.
- Volcar `~/.claude/settings.json` puede mostrar secretos — guarda permisos viejos — usar Grep de las claves necesarias.
- git abrevia opciones largas (`--disc` = `--discard-changes`) — denegar por nombre completo no basta — se deniega toda opción larga en `switch` y `checkout`.
- Los heredocs largos con comillas triples o barras invertidas fallan en Git Bash — usar Write/Edit o un script.
- `node --test scripts/` falla en Node 25 sin detalle — usar `node --test scripts/*.test.mjs`.
- La consola de Windows usa cp1252 y no imprime «→» — los scripts de Python hacen `sys.stdout.reconfigure(encoding="utf-8")`.
- `--basetemp` de pytest no crea la carpeta padre — la copia del sabotaje pasa el suyo junto a la copia.
- Con poca memoria Claude Code mata lo que va en segundo plano — instalaciones, sabotajes y tests en primer plano, de uno en uno.
- En Windows, `allow_reuse_address` deja enlazar un puerto ocupado sin error — comprobar quién responde antes de fiarse de un servidor local.
- Un `sed -i` de Git Bash cambia finales de línea — editar con Write/Edit.

## De este proyecto
- `git switch -c` denegado en PowerShell — la denegación de `-C` (forzar) no distingue mayúsculas allí — crear ramas desde la herramienta Bash, donde `-c` sí está permitido.
- Un comando encadenado se deniega si cualquier parte coincide con una regla (`git switch` más un `--fix` posterior) — ejecutar git y las herramientas por separado.
- Todos los tests dan `ConnectionTimeout` — PostgreSQL del puerto 54318 está apagado (los cierres y `npm run dev` lo paran al terminar) — arrancarlo con `pg_ctl start -w -D datos/postgres/data -o "-h 127.0.0.1 -p 54318"` o con `npm run dev`; comprobar con `pg_ctl status`.
- Un `required=False` que sobrevive al sabotaje en un campo de archivos — el `clean` propio no mira `required`, solo cambia el atributo HTML — se cubre comprobando que el HTML del campo no lo lleve.
- El Grep (ripgrep) no entra en `.venv/` — respeta el `.gitignore` — para leer código de Django usar `grep -rn` en Bash sobre la ruta exacta.
- `RemovedInDjango2028Warning` por `EMAIL_*` — Django 6.1 los sustituye por `MAILERS` — resuelto: `settings.py` define `MAILERS["default"]`; no volver a poner `EMAIL_BACKEND` ni `EMAIL_HOST` como ajustes de Django.
- Todo sale "ningún test ejecuta esa línea" en el sabotaje — pytest-django sube buscando `manage.py` y las copias de `.temporal/` importan el repo real — `django_find_project = false` en `pyproject.toml`.
- Un módulo sale con «0 vivos» sin haberse saboteado — el sabotaje salta en silencio lo que no está en `SABOTEABLES` o no tiene `test_<módulo>.py` (le pasó a `correos.py` en la Fase 3, y después a `formularios_partes` y `servicios_resolucion`) — resuelto: se elige por el comienzo del nombre y un test falla si un módulo con lógica queda fuera. Ojo: `cerrar paso` solo sabotea `flujo`, `permisos` y `validadores`; servicios y formularios tocados se sabotean a mano.
- `aprobar` aceptaba un problema «En desarrollo» — `en_desarrollo -> disponible` es válida para el seguimiento — cada acción valida su origen además de la tabla (`validar_aprobacion`, `destinos_de_seguimiento`).
- La extensión de Chrome no conecta y no se pueden ver las pantallas — pasa a menudo en este PC — renderizar con `Client` dentro de una transacción revertida y capturar con Edge en `--headless=new`, con un iframe para llegar a 360 px.
- Un SMTP que acepta y calla no lanza `TimeoutError` sino `SMTPServerDisconnected` — smtplib envuelve el fallo de lectura — capturar ambos (`correos.SIN_RESPUESTA`); se descubrió probando contra un socket real.
- `function unaccent(character varying) does not exist` al buscar en el catálogo — la extensión se crea con la migración `0003` y una base de desarrollo sin migrar no la tiene — `manage.py migrate`; en producción, el usuario de la base debe poder crear extensiones (superusuario, o dueño de la base en PostgreSQL 13+).
- Python o Django con código en línea (`manage.py shell -c`, heredocs) lo bloquea el permiso de la sesión — la regla es «el código ejecutable va en scripts guardados» — escribirlo en `.temporal/` y lanzarlo por ruta (así se hizo `.temporal/capturas/generar.py`, que ya renderiza el catálogo con datos de ejemplo).
- El hook PostToolUse no puede deshacer una escritura — el código 2 solo avisa a Claude — el freno real a más de 600 líneas es el guardián en el hook Stop.
- Un módulo de consultas sale con «1/1 detectados» y parece blindado — el motor de sabotaje solo muta operadores, constantes y guardas, no los filtros de un queryset (`filter(estado=…)`, `order_by`, `Count(filter=…)`) — para esos, mutar a mano cada filtro y ver el test en rojo (`.temporal/mutar_a_mano.py`: 39 de 39 en solicitudes, catálogo, ficha y reparto al cerrar la 5c).
- «0 vivos» falsos con `--hilos` mayor que 1 (hasta el 2026-12-10) — las copias compartían la base de pruebas: al chocar, pytest fallaba y contaba como «detectado», y la huella guardaba el módulo como limpio — resuelto: cada copia usa su base (`correr`) y hay test. Las cifras de sabotaje de commits anteriores salieron con ese fallo.
- `.temporal/capturas/generar.py` desaparece y `Client` falla con «null value in column nivel» — la limpieza de cada cierre borra `.temporal/` y la base de desarrollo `banco_prueba` puede quedarse sin migrar — recrear el script (renderiza con `Client` en una transacción revertida y `<base href>` al servidor del 8001; Edge `--headless=new` con un iframe de 360 px) y correr `POSTGRES_DB=banco_prueba manage.py migrate`. Los iconos salen vacíos en esas capturas: un sprite externo no carga desde `file://`.
- Mejor forma de capturar (2026-12-10) — un test en `.temporal/capturas/` que use `pruebas/problemas/ayudas.py`, copie `static/` junto al HTML y lo sirva con `python -m http.server`: base de pruebas con reversión sola, iconos visibles y el iframe de 360 px puede medir `scrollWidth`.
- `pytest -c pyproject.toml` denegado — la regla `*python* -c *` (contra el código en línea) lo coge — no hace falta: pytest encuentra `pyproject.toml` solo.
- `INICIAR.bat` abría el portal sin datos de ejemplo — su `powershell -Command` largo no llegaba a ejecutarse («El sistema no puede ejecutar el programa especificado», código 9020; causa sin identificar) y nadie veía el error — resuelto: la lógica vive en `scripts/cargar_demo.mjs`. Para probar el arranque limpio: apagar el portal, apartar `datos` y abrir `INICIAR.bat`.
- Una corrección de CSS no se ve en la captura repetida — Edge reutiliza la caché del mismo `--user-data-dir` con `http.server` — usar un perfil nuevo en cada tanda.
