---
paths:
  - "docs/mapa/**"
  - "**/CLAUDE.md"
---

# Reglas de la red de mapas

- **Formato de entrada:** una línea por archivo, `` - `ruta/desde/la/raiz` — qué hace ``. El guardián
  solo reconoce las entradas que empiezan por `` - `ruta` `` o `` | `ruta` ``.
- Una entrada de **carpeta** (`` - `ruta/carpeta/` ``) es válida pero **no** cubre su contenido, salvo
  que su línea lleve `(externo)`: solo para material externo o binario, nunca para esconder código propio.
- Las descripciones dicen **qué hace y cuándo tocarlo**, no cómo está implementado. Máximo una línea.
- **Sinónimos** entre corchetes cuando un concepto tiene varios nombres, para que un Grep en
  `docs/mapa/` acierte: `[relevo, CF, siguiente sesión]`.
- Lo planificado que aún no existe se marca `(pendiente)` en la misma línea; el guardián lo ignora.
- Todo mapa de `docs/mapa/` figura en `00-indice.md`. El `CLAUDE.md` de cada pieza de `banco/` figura en su mapa.
- **Límites (el guardián los aplica):** `00-indice.md` ≤ 120 líneas; cada mapa ≤ 200; el `CLAUDE.md`
  de una pieza ≤ 80; el `CLAUDE.md` raíz ≤ 150. Si uno crece, se divide y se enlaza desde el índice.
- Después de cambiar un mapa: `node scripts/guardian.mjs`.
