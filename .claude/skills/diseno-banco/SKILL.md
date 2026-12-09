---
name: diseno-banco
description: Lenguaje visual y reglas de UX del Banco de problemas - identidad azul y blanca de la UCI, tipografía, color, catálogo, formularios, estados, accesibilidad AA y responsive. Úsala SIEMPRE antes de diseñar, proponer o tocar plantillas, CSS o cualquier pantalla, junto con frontend-design.
---

# Diseño del Banco de problemas

El portal es un **archivo vivo de preguntas de investigación**. Debe sentirse serio, claro y confiable,
como una buena biblioteca universitaria. Quien entra busca un problema para su tesis: lo primero es encontrarlo.

## 1. Prohibido por genérico
- Degradados morado-azul, glassmorphism, héroes con ilustración de stock, contadores decorativos.
- Animaciones de entrada, parallax o cualquier movimiento sin función. Solo hover y foco.
- Secciones a pantalla completa, scroll por saltos, bordes gruesos de color y esquinas casi rectas
  (así eran las primeras pantallas y el dueño las rechazó por viejas).

## 2. Identidad (decisión del dueño, 2026-11-23: «limpia y moderna»)
- Azul UCI como identidad (cabecera y héroe azules, dorado para la acción principal) sobre fondo claro.
- **Tarjetas** blancas con esquinas amplias (`--radio-lg`), borde fino y sombra suave (`--sombra-1`, y
  `--sombra-2` al pasar el ratón); chips redondeados para nivel y temática; mucho aire.
- **Iconos de Lucide** en cada dato, filtro, acción y estado: `{% include "_icono.html" with nombre="search" %}`.
  Un icono nuevo se añade a la lista de `scripts/iconos.mjs` y se regenera el sprite. Nunca SVG a mano ni CDN.
- Tipografía autoalojada: Plus Jakarta Sans (variable) para todo; títulos en 700 con tracking leve.
- Tokens en `static/css/tokens.css`; componentes compartidos (botón, chip, estado, panel, icono) en `base.css`.

## 3. Pantallas
- **Catálogo:** buscador grande con icono, nivel como control segmentado, filtros visibles (institución,
  temática, proyecto, estado) y tarjetas. Los filtros quedan en la URL para poder compartirlos.
- **Detalle:** problema, justificación e impacto, entidad, metadatos, estado y adjuntos.
- **Proponer:** un formulario con grupos claros, ayuda breve y errores junto a cada campo.
- **Mis propuestas:** una sola lista con estado, motivo y acción de corregir si fue devuelta.
- **Revisión:** cola de trabajo densa; las acciones irreversibles piden confirmación y motivo.

## 4. Estados
Cada estado tiene nombre visible y forma propia: nunca se comunica solo con color.
`Pendiente`, `Devuelta`, `Rechazada`, `Fusionada`, `Disponible`, `En desarrollo`, `Resuelto`.
Toda lista tiene estado vacío con la siguiente acción posible.

## 5. Accesibilidad y responsive (no se negocia)
- Contraste AA (4,5:1), foco visible, todo operable con teclado, `label` en cada campo.
- Objetivos de clic de al menos 44 px. Respeta `prefers-reduced-motion`.
- Diseñado primero para móvil y conexiones lentas: páginas ligeras, sin imágenes decorativas.
- Se comprueba en 360 px y 1280 px antes de dar una pantalla por terminada.
