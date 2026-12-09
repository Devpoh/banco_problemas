// Genera static/img/iconos.svg con los iconos de Lucide que usan las plantillas.
// Uso: node scripts/iconos.mjs <carpeta icons de lucide-static>
// (npm pack lucide-static; tar -xzf ... package/icons). Para añadir un icono, se añade su nombre aquí.
import { readFileSync, writeFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

export const ICONOS = [
  'arrow-left', 'arrow-right', 'ban', 'bell', 'book-open','building-2', 'calendar', 'check', 'chevron-down',
  'circle-alert', 'circle-check', 'circle-dot', 'clipboard-list', 'clock', 'download',
  'eye-off', 'file-text', 'flask-conical', 'folder-kanban', 'git-merge', 'graduation-cap',
  'house', 'inbox', 'info', 'layout-list', 'lightbulb', 'loader-circle', 'lock', 'log-in',
  'log-out', 'mail', 'menu', 'paperclip', 'pencil', 'plus', 'search', 'send', 'settings',
  'shield-check', 'sliders-horizontal', 'sparkles', 'tag', 'target', 'triangle-alert',
  'undo-2', 'user', 'user-plus', 'users', 'x',
];

export function construirSprite(carpeta, nombres = ICONOS) {
  const simbolos = nombres.map((nombre) => {
    const svg = readFileSync(join(carpeta, `${nombre}.svg`), 'utf8');
    const dentro = svg.slice(svg.indexOf('>', svg.indexOf('<svg')) + 1, svg.lastIndexOf('</svg>'));
    return `<symbol id="${nombre}" viewBox="0 0 24 24">${dentro.trim()}</symbol>`;
  });
  return `<svg xmlns="http://www.w3.org/2000/svg">\n${simbolos.join('\n')}\n</svg>\n`;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const carpeta = process.argv[2];
  if (!carpeta) {
    console.error('Falta la carpeta icons de lucide-static.');
    process.exit(1);
  }
  const destino = join(dirname(fileURLToPath(import.meta.url)), '..', 'static', 'img', 'iconos.svg');
  writeFileSync(destino, construirSprite(carpeta));
  console.log(`${ICONOS.length} iconos en ${destino}`);
}
