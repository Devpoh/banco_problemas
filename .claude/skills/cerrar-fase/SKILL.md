---
name: cerrar-fase
description: Cierra una fase entera del plan del Banco de problemas - verificación completa, sabotaje de toda la lógica de la fase con 0 vivos, respaldo git bundle comprobado, estado actualizado y aviso del modelo y esfuerzo que pide la fase siguiente. Úsala cuando todos los pasos de la fase estén cerrados y su "hecha cuando" se cumpla.
---

# Cerrar fase

1. Repasa el **"Hecha cuando"** de la fase en su archivo de `.claude/plans/plan-maestro.md`. Cada punto se comprueba de
   verdad (test, medida o comando), no de memoria. Lo que falte se termina ahora. La revisión de código
   y de seguridad la haces tú leyendo el diff en la sesión principal: **nunca con subagentes**.
2. `node scripts/cerrar.mjs fase --desde <rama de la fase anterior>`. Hace: verificación completa (no se
   repite si nada cambió desde el último verde), sabotaje de toda la fase, respaldo `git bundle` en
   `D:\Respaldos\Banco-de-problemas\` comprobado con `git bundle verify`, limpieza y métricas.
3. **Recorrido real:** prueba en el navegador lo que la fase entrega, con cada rol implicado.
4. Actualiza `docs/mapa/estado.md` y el estado de las fases en `00-indice.md`. Commit de cierre en la rama
   de la fase y árbol limpio.
5. **Siguiente fase:** di exactamente "pon el modelo X con el esfuerzo Y" (tabla del plan maestro) y
   **no empieces hasta que el dueño confirme**. En automático nunca se para: se anota el modelo recomendado
   en `estado.md` y se sigue.
6. Al cambiar de fase conviene `/clear`: el hook de inicio repone el estado.
