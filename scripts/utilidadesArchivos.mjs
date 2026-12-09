// Utilidades compartidas por el guardián y los hooks de Claude Code.
import { readFileSync } from 'node:fs';
import { extname } from 'node:path';

/** A partir de aquí el hook avisa para dividir con calma. */
export const LIMITE_AVISO = 500;
/** A partir de aquí el hook bloquea y el guardián falla. */
export const LIMITE_LINEAS = 600;

/** Tamaños máximos de la red de mapas: el guardián los aplica. */
export const LIMITES_MAPA = {
  indice: 120, // docs/mapa/00-indice.md, se carga en cada sesión
  mapa: 200, // cualquier otro docs/mapa/*.md
  pieza: 80, // CLAUDE.md de un subpaquete de banco/
  raiz: 150, // CLAUDE.md de la raíz
};

const EXTENSIONES_TEXTO = new Set([
  '.js', '.mjs', '.cjs', '.json', '.md', '.html', '.css', '.yml', '.yaml', '.txt',
  '.py', '.toml', '.cfg', '.ini', '.ps1', '.bat', '.sh',
]);

// Generados o datos: no cuentan para el límite de líneas.
const EXENTOS_DE_LIMITE = [
  /(^|\/)package-lock\.json$/,
  /(^|\/)migrations\/\d{4}_[^/]+\.py$/, // las genera Django
  /(^|\/)static\/vendor\//, // librerías de terceros, sin tocar
];

/** Ruta con barras normales, para comparar igual en Windows y Linux. */
export function normalizar(ruta) {
  return ruta.replaceAll('\\', '/');
}

export function esTexto(ruta) {
  return EXTENSIONES_TEXTO.has(extname(ruta).toLowerCase());
}

export function exentoDeLimite(ruta) {
  const r = normalizar(ruta);
  return EXENTOS_DE_LIMITE.some((patron) => patron.test(r));
}

export function contarLineasTexto(texto) {
  if (texto.length === 0) return 0;
  const lineas = texto.split('\n').length;
  return texto.endsWith('\n') ? lineas - 1 : lineas;
}

export function contarLineas(ruta) {
  return contarLineasTexto(readFileSync(ruta, 'utf8'));
}

/** 'ok' | 'aviso' | 'bloqueo' según el número de líneas. */
export function nivelDeLineas(lineas) {
  if (lineas > LIMITE_LINEAS) return 'bloqueo';
  if (lineas > LIMITE_AVISO) return 'aviso';
  return 'ok';
}
