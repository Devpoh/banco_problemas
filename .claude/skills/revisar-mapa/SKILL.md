---
name: revisar-mapa
description: Audita y repara la red de mapas del Banco de problemas (docs/mapa y los CLAUDE.md de cada pieza de banco/). Corrige entradas rotas, añade archivos sin mapear, mejora descripciones vagas y divide mapas que crecieron. Úsala cuando el guardián falle o cuando el mapa no te haya llevado directo a algo.
---

# Revisar mapa

1. `node scripts/guardian.mjs` y corrige primero lo que señale:
   - **Sin entrada:** añade la línea al mapa que le toca según `00-indice.md`.
   - **Entrada rota:** busca a dónde se movió (Grep acotado por el nombre) y corrige la ruta, o bórrala.
   - **Pieza incompleta:** crea el `CLAUDE.md` del subpaquete de `banco/`.
   - **Archivo largo** (> 600): divídelo por tema y actualiza el mapa.
   - **Mapa largo:** divídelo y enlázalo desde el índice.
2. Calidad, no solo existencia: cada descripción dice qué hace y cuándo tocarlo; hay sinónimos entre
   corchetes donde un concepto tiene varios nombres; la sección "Quiero hacer X → ve a Y" del índice
   cubre las tareas frecuentes.
3. Si algo te costó encontrar en esta sesión, añade el atajo que te habría llevado directo.
4. Repite el guardián hasta que no muestre nada.
