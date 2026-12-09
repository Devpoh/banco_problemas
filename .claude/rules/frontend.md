---
paths:
  - "templates/**"
  - "static/**"
---

# Reglas — Frontend

- Antes de tocar UI, leer las skills `diseno-banco` y `frontend-design:frontend-design`.
- HTML semántico con plantillas Django. Debe funcionar sin JavaScript; htmx solo mejora los filtros.
- Sin CDN, fuentes remotas ni estilos o scripts en línea: la CSP debe poder ser estricta.
- Colores, espacios y tipografía salen de las variables de `static/css/tokens.css`.
- Librerías de terceros solo en `static/vendor/`, con versión fijada.
- Texto del usuario siempre escapado: `|safe` y `mark_safe` están prohibidos sobre datos de usuarios.
- Todo formulario POST lleva `{% csrf_token %}`.
