---
paths:
  - "banco/**/*.py"
  - "config/**/*.py"
  - "manage.py"
---

# Reglas — Django

- Antes de escribir algo, comprobar si Django o allauth ya lo resuelven.
- **Dónde va cada cosa:** reglas de estados en `flujo.py`; quién puede qué en `permisos.py`; cambios de
  datos con varias filas en `servicios.py`; lecturas reutilizadas en `consultas.py`; vistas finas.
- Un cambio de estado pasa **siempre** por `servicios.py`, dentro de `transaction.atomic()` y con
  `select_for_update()` sobre el problema. Nunca se asigna `estado` desde una vista o formulario.
- Los correos se envían con `transaction.on_commit`. Si el envío falla, se registra y el cambio de
  estado no se revierte.
- Formularios con `fields` explícitos, nunca `__all__`. Nunca se aceptan `autor`, `estado` ni rol desde el cliente.
- Toda lista usa paginación y `select_related` o `prefetch_related` cuando muestra relaciones.
- Cada cambio de modelo lleva su migración. No se edita una migración ya aplicada en producción.
- Los valores de entorno se leen solo en `config/settings.py`.
- Sin señales de Django para reglas de negocio: el flujo debe poder leerse de arriba abajo.
