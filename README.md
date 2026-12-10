# Banco de problemas

Portal web donde la comunidad propone problemas de investigación, quienes investigan los validan y
cualquiera consulta los aprobados por nivel (pregrado, maestría o doctorado), institución y temática.
Empieza en la Universidad de las Ciencias Informáticas (UCI) y admite otras instituciones.

## Qué hace

- **Cuentas** con nombre y apellidos: hacen falta para proponer y para solicitar, y se cambian en
  «Mi nombre».
- **Proponer** problemas con adjuntos y partes sugeridas, seguir su estado y corregir lo devuelto.
  Si algo falta, un aviso arriba lleva a cada campo (también al revisar).
- **Repartir:** el administrador asigna quién revisa cada propuesta y ve el historial con fecha, hora y
  persona, los tiempos de revisión y las propuestas atrasadas (más de 15 días).
- **Revisar:** editar, clasificar, dividir en partes con su nivel, adjuntar documentos de apoyo,
  aprobar, devolver, rechazar y fusionar propuestas.
- **Solicitar** una parte libre como tema de tesis, con su tutor. Quien revisa acepta o rechaza, libera
  la parte o la marca resuelta con el año y la referencia de la tesis. El estado del problema
  (disponible, en desarrollo o resuelto) se calcula desde sus partes.
- **Consultar** el catálogo público con búsqueda en español y filtros; cada ficha muestra sus partes,
  las tesis aceptadas y los documentos de apoyo, nunca correos.
- **Avisar** por correo y en una campana de notificaciones.

## Roles

| Rol | Qué puede hacer |
| --- | --- |
| Visitante | Ver el catálogo y las fichas publicadas |
| Miembro | Proponer problemas, seguir los suyos y solicitar una parte como tema de tesis |
| Investigador | Revisar las propuestas que le asignan en su institución y decidir sus solicitudes de tesis |
| Administrador | Repartir, revisar todo y gestionar usuarios, instituciones y temáticas |

## Tecnologías

Django 6.1, PostgreSQL, plantillas con CSS propio, htmx 2 y django-allauth. Sin recursos externos:
fuentes, iconos y scripts van dentro del proyecto.

## Cómo ejecutarlo en Windows

Requisitos: Python 3.13, Node.js y PostgreSQL 17.

```bat
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
npm run dev
```

`npm run dev` crea una base de datos propia en `datos/`, aplica las migraciones y abre el portal en
<http://127.0.0.1:8000/>. Para cargar los datos de ejemplo, con el portal en marcha y en otra ventana:

```bat
.venv\Scripts\python manage.py loaddata datos_demo\demo.json
```

Las cuentas de ejemplo están en [`LEEME.txt`](LEEME.txt). Son solo para pruebas locales: nunca se
cargan en un servidor real.

## Calidad

```bat
node scripts/verificar.mjs
```

Revisa los mapas de documentación, ejecuta Ruff, mypy estricto, las comprobaciones de Django y las
pruebas. La lógica crítica se somete además a pruebas de sabotaje (`scripts/sabotaje.py`): se rompe el
código a propósito para comprobar que las pruebas lo detectan.

## Estructura

| Carpeta | Contenido |
| --- | --- |
| `banco/cuentas/` | Usuarios, instituciones y roles |
| `banco/problemas/` | Problemas: estados, permisos, reparto, revisión, partes, tesis y catálogo |
| `config/` | Configuración de Django |
| `templates/`, `static/` | Pantallas y estilos |
| `pruebas/` | Pruebas automáticas |
| `docs/mapa/` | Arquitectura, decisiones y estado del proyecto |

## Avance

El trabajo se organiza en [hitos](https://github.com/Devpoh/banco_problemas/milestones), uno por fase,
cada uno con su lista de tareas. El plan completo está en
[`.claude/plans/plan-maestro.md`](.claude/plans/plan-maestro.md).
