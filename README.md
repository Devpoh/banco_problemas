# Banco de problemas

Portal web donde la comunidad propone problemas de investigación, quienes investigan los validan y
cualquiera consulta los aprobados por nivel (pregrado, maestría o doctorado), institución y temática.
Empieza en la Universidad de las Ciencias Informáticas (UCI) y admite otras instituciones.

## Qué hace

- **Proponer** problemas con adjuntos, seguir su estado y corregir lo devuelto.
- **Repartir** (en la rama `fase-05c-reparto-partes`, pendiente de prueba): el administrador asigna
  quién revisa cada propuesta y ve el historial con fecha, hora y persona, los tiempos de revisión y
  las propuestas atrasadas (más de 15 días).
- **Revisar:** editar, clasificar, aprobar, devolver, rechazar y fusionar propuestas.
- **Consultar** el catálogo público con búsqueda en español y filtros.
- **Avisar** por correo y en una campana de notificaciones.

## Roles

| Rol | Qué puede hacer |
| --- | --- |
| Visitante | Ver el catálogo y las fichas publicadas |
| Miembro | Proponer problemas y seguir los suyos |
| Investigador | Revisar las propuestas que le asignan en su institución |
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
| `banco/problemas/` | Problemas: estados, permisos, reparto, revisión y catálogo |
| `config/` | Configuración de Django |
| `templates/`, `static/` | Pantallas y estilos |
| `pruebas/` | Pruebas automáticas |
| `docs/mapa/` | Arquitectura, decisiones y estado del proyecto |

## Avance

El trabajo se organiza en [hitos](https://github.com/Devpoh/banco_problemas/milestones), uno por fase,
cada uno con su lista de tareas. El plan completo está en
[`.claude/plans/plan-maestro.md`](.claude/plans/plan-maestro.md).
