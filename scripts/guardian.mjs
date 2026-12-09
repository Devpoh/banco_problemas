#!/usr/bin/env node
// Guardián del mapa: comprueba que la red de mapas (docs/mapa + CLAUDE.md de cada pieza) y los
// archivos reales coinciden, que nada pasa del límite de líneas y que los mapas no engordan.
// Sin errores no imprime nada (no gasta tokens en el hook). Con errores sale con código 1.
// Uso: node scripts/guardian.mjs [--detalle]
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { basename, dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  LIMITE_LINEAS, LIMITES_MAPA, contarLineasTexto, esTexto, exentoDeLimite,
  normalizar,
} from './utilidadesArchivos.mjs';

// Todo archivo dentro de estas carpetas debe tener entrada en algún mapa.
const CARPETAS_MAPEADAS = ['banco', 'config', 'pruebas', 'scripts', '.claude', 'docs'];

// Nunca se recorren (por nombre, en cualquier nivel).
const CARPETAS_IGNORADAS = new Set([
  'node_modules', '.git', '.venv', '__pycache__', '.pytest_cache', '.ruff_cache', '.mypy_cache',
  '.hypothesis', 'dist', 'coverage', '.temporal', 'migrations', 'staticfiles',
]);

// Nunca se recorren (por ruta desde la raíz): memoria de Claude, adjuntos, datos locales y las
// librerías de terceros que trae la copia de prueba.
const RUTAS_IGNORADAS = new Set(['.claude/memoria', 'media', 'datos', 'librerias']);

// No necesitan entrada propia en el mapa.
const SIN_ENTRADA = [
  /\.test\.(mjs|js)$/,
  /(^|\/)test_[^/]+\.py$/,
  /(^|\/)conftest\.py$/,
  /(^|\/)__init__\.py$/,
  /^\.claude\/settings\.local\.json$/,
  /^docs\/mapa\/00-indice\.md$/, // lo importa CLAUDE.md directamente
  /\.(wav|ogg|flac|mp3|png|jpe?g|webp|gif|svg|ico|woff2?|ttf|otf)$/i, // binarios: se mapea su carpeta
];

// Entrada de mapa: `ruta` al inicio de un elemento de lista o de una fila de tabla.
const PATRON_ENTRADA = /^\s*(?:[-*]|\|)\s*`([^`]+)`/;

function listarArchivos(carpeta, raiz) {
  if (!existsSync(carpeta)) return [];
  const archivos = [];
  for (const nombre of readdirSync(carpeta)) {
    if (CARPETAS_IGNORADAS.has(nombre)) continue;
    const ruta = join(carpeta, nombre);
    if (RUTAS_IGNORADAS.has(normalizar(relative(raiz, ruta)))) continue;
    if (statSync(ruta).isDirectory()) archivos.push(...listarArchivos(ruta, raiz));
    else archivos.push(ruta);
  }
  return archivos;
}

/**
 * Piezas: cada subpaquete de banco/ (carpeta con `__init__.py`) necesita su CLAUDE.md. Una carpeta sin
 * Python pero con CLAUDE.md también es pieza: su CLAUDE.md es su mapa.
 */
function piezas(raiz) {
  const lista = [];
  const paquete = join(raiz, 'banco');
  if (!existsSync(paquete)) return lista;
  for (const nombre of readdirSync(paquete)) {
    const carpeta = join(paquete, nombre);
    const conMapa = ['__init__.py', 'CLAUDE.md'].some((a) => existsSync(join(carpeta, a)));
    if (statSync(carpeta).isDirectory() && conMapa) {
      lista.push({ carpeta, requeridos: ['CLAUDE.md'] });
    }
  }
  return lista;
}

function pareceRuta(texto) {
  if (/[\s<>*{}]/.test(texto)) return false; // comandos, plantillas o globs
  return texto.includes('/') || /\.[a-z0-9]+$/i.test(texto);
}

/**
 * Lee las entradas de todos los mapas. Una entrada de carpeta es válida pero NO cubre su contenido,
 * salvo que su línea lleve `(externo)`: si no, nombrar `scripts/` en arquitectura.md taparía
 * cualquier archivo sin mapear de dentro.
 */
function leerEntradas(raiz, mapas) {
  const archivos = new Set();
  const carpetas = [];
  const rotas = [];
  const rel = (r) => normalizar(relative(raiz, r));
  for (const mapa of mapas) {
    readFileSync(mapa, 'utf8').split('\n').forEach((linea, i) => {
      if (/\(pendiente[^)]*\)/.test(linea)) return;
      const coincidencia = linea.match(PATRON_ENTRADA);
      if (!coincidencia || !pareceRuta(coincidencia[1])) return;
      const ruta = coincidencia[1].replace(/\/$/, '');
      const existente = [join(raiz, ruta), join(dirname(mapa), ruta)].find((c) => existsSync(c));
      if (!existente) rotas.push(`${rel(mapa)}:${i + 1} → \`${ruta}\` no existe`);
      else if (statSync(existente).isDirectory()) {
        if (/\(externo\)/.test(linea)) carpetas.push(`${rel(existente)}/`);
      }
      else archivos.add(rel(existente));
    });
  }
  return { cubierta: (r) => archivos.has(r) || carpetas.some((c) => r.startsWith(c)), rotas };
}

function limiteDeMapa(r) {
  if (r === 'CLAUDE.md') return LIMITES_MAPA.raiz;
  if (r === 'docs/mapa/00-indice.md') return LIMITES_MAPA.indice;
  if (r.startsWith('docs/mapa/') && r.endsWith('.md')) return LIMITES_MAPA.mapa;
  if (basename(r) === 'CLAUDE.md') return LIMITES_MAPA.pieza;
  return null;
}

/** Revisa el proyecto que hay en `raiz` y devuelve los errores por tipo. */
export function revisar(raiz) {
  const rel = (r) => normalizar(relative(raiz, r));
  const errores = { sinMapa: [], rotas: [], piezas: [], largos: [], mapasLargos: [] };
  const lasPiezas = piezas(raiz);
  const mapas = listarArchivos(join(raiz, 'docs', 'mapa'), raiz).filter((r) => r.endsWith('.md'));
  for (const p of lasPiezas) {
    const local = join(p.carpeta, 'CLAUDE.md');
    if (existsSync(local)) mapas.push(local);
    for (const requerido of p.requeridos) {
      if (!existsSync(join(p.carpeta, requerido))) errores.piezas.push(`${rel(p.carpeta)} no tiene ${requerido}`);
    }
  }
  const { cubierta, rotas } = leerEntradas(raiz, mapas);
  errores.rotas = rotas;

  for (const carpeta of CARPETAS_MAPEADAS) {
    for (const archivo of listarArchivos(join(raiz, carpeta), raiz)) {
      const r = rel(archivo);
      if (!SIN_ENTRADA.some((p) => p.test(r)) && !cubierta(r)) errores.sinMapa.push(r);
    }
  }

  for (const archivo of listarArchivos(raiz, raiz)) {
    if (!esTexto(archivo)) continue;
    const r = rel(archivo);
    const texto = readFileSync(archivo, 'utf8');
    const lineas = contarLineasTexto(texto);
    const tope = limiteDeMapa(r);
    if (tope !== null && lineas > tope) errores.mapasLargos.push(`${r} (${lineas} líneas, máximo ${tope})`);
    if (!exentoDeLimite(archivo) && lineas > LIMITE_LINEAS) errores.largos.push(`${r} (${lineas} líneas)`);
  }
  return errores;
}

const TITULOS = {
  sinMapa: 'Archivos sin entrada en el mapa (añádelos a su mapa)',
  rotas: 'Entradas del mapa que apuntan a algo que no existe (corrígelas o bórralas)',
  piezas: 'Piezas incompletas (cada subpaquete de banco/ necesita su CLAUDE.md)',
  largos: `Archivos de más de ${LIMITE_LINEAS} líneas (divídelos por tema)`,
  mapasLargos: 'Mapas o CLAUDE.md por encima de su tamaño (divídelos y enlázalos desde el índice)',
};

export function informe(errores) {
  return Object.entries(errores)
    .filter(([, lista]) => lista.length > 0)
    .map(([clave, lista]) => `${TITULOS[clave]}:\n${lista.map((e) => `  - ${e}`).join('\n')}`)
    .join('\n');
}

const esPrincipal = process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (esPrincipal) {
  const raiz = join(dirname(fileURLToPath(import.meta.url)), '..');
  const errores = revisar(raiz);
  const total = Object.values(errores).reduce((n, lista) => n + lista.length, 0);
  if (total > 0) {
    process.stderr.write(`Guardián: ${total} problema(s).\n${informe(errores)}\n`);
    process.exit(1);
  }
  if (process.argv.includes('--detalle')) console.log('Guardián: mapa y archivos en orden.');
}
