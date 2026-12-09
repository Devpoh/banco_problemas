# Pieza: cuentas

Usuario por correo, instituciones y roles. No importa nada de `problemas`.

- `banco/cuentas/__init__.py` — marca el paquete
- `banco/cuentas/apps.py` — registro de la app
- `banco/cuentas/models.py` — `Usuario`, `Institucion` y "Comunidad general"; tocar para cambiar datos de cuenta
- `banco/cuentas/roles.py` — `Rol` y sus etiquetas, sin Django para que `permisos` siga puro [roles]
- `banco/cuentas/admin.py` — panel para instituciones y asignación de roles
- `banco/cuentas/migrations/__init__.py` — marca el paquete de migraciones
- `banco/cuentas/migrations/0001_initial.py` — crea Institucion y Usuario
- `banco/cuentas/migrations/0002_siglas_repetibles.py` — permite repetir siglas entre instituciones
- `banco/cuentas/migrations/0003_etiqueta_institucion.py` — escribe "institución" con tilde en el panel

El rol decide el acceso al panel: `Usuario.save` sincroniza `is_staff` e `is_superuser`.
