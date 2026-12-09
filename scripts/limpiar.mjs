#!/usr/bin/env node
// Limpieza automática de basura (dueño, 18/11/2026: "cada vez que se pueda eliminar algo que sea
// basura se elimina para ahorrar espacio", y en C: no hay espacio). Corre al final de cada cierre
// de paso y de fase (scripts/cerrar.mjs). Solo borra una LISTA CERRADA de cosas que se regeneran
// solas, dentro de `.temporal/` y las carpetas `__pycache__` del código. Nunca toca código,
// `datos/`, `media/`, respaldos ni el historial de git: cualquier otra ruta se rechaza.
// Uso: node scripts/limpiar.mjs [--simular]   (con --simular solo cuenta, no borra)
import { appendFileSync, existsSync, lstatSync, mkdirSync, readdirSync, rmSync, statSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { dentroDeReal } from './rutasPermitidas.mjs';
import { normalizar } from './utilidadesArchivos.mjs';

const DIA = 24 * 3600 * 1000;
export const DIAS_DE_LOGS = 14;

// Carpetas de `.temporal/` que se regeneran solas (se borran enteras).
const CARPETAS_BASURA = [
  '.temporal/sabotaje', '.temporal/pytest-tmp', '.temporal/pruebas', '.temporal/ruff_cache',
  '.temporal/mypy_cache', '.temporal/pycache', '.temporal/ab', '.temporal/tmp', '.temporal/cache/pip',
];
const MANTENER_VACIAS = new Set(['.temporal/tmp']); // TEMP apunta aquí: se recrea vacía
const ARCHIVOS_BASURA = ['.temporal/.coverage', '.temporal/.cobertura-sabotaje'];
// Dentro de estas carpetas, los archivos con más de N días.
const CARPETAS_CON_CADUCIDAD = [['.temporal/logs', DIAS_DE_LOGS]];
// Logs sueltos que dejan mis comandos en la raíz de `.temporal/`: más de 1 día.
const LOGS_SUELTOS = /^\.temporal\/[^/]+\.log$/;
// `__pycache__` solo en el código propio.
const CARPETAS_DE_CODIGO = ['banco', 'config', 'pruebas', 'scripts'];

/** Lo único que se puede borrar: debajo de `.temporal/` o un `__pycache__` de una carpeta de código. */
export function esBorrable(rel) {
  const r = normalizar(rel);
  if (r.includes('..')) return false;
  if (r.startsWith('.temporal/') && r.length > '.temporal/'.length) return true;
  const partes = r.split('/');
  return CARPETAS_DE_CODIGO.includes(partes[0]) && partes.at(-1) === '__pycache__';
}

function tamano(ruta) {
  const s = lstatSync(ruta);
  if (!s.isDirectory()) return s.size;
  return readdirSync(ruta).reduce((suma, n) => suma + tamano(join(ruta, n)), 0);
}

function buscarPycache(carpeta, salida) {
  for (const nombre of readdirSync(carpeta)) {
    const ruta = join(carpeta, nombre);
    if (!lstatSync(ruta).isDirectory()) continue;
    if (nombre === '__pycache__') salida.push(ruta);
    else if (nombre !== '.venv' && nombre !== 'node_modules') buscarPycache(ruta, salida);
  }
}

/** Qué se borraría: [{ rel, bytes, vaciar }]. No toca nada. */
export function candidatos(raiz, ahora = Date.now()) {
  const lista = [];
  const rel = (ruta) => normalizar(relative(raiz, ruta));
  const sumar = (ruta, vaciar = false) => {
    if (existsSync(ruta)) lista.push({ rel: rel(ruta), bytes: tamano(ruta), vaciar });
  };
  for (const c of CARPETAS_BASURA) sumar(join(raiz, c), MANTENER_VACIAS.has(c));
  for (const a of ARCHIVOS_BASURA) sumar(join(raiz, a));
  for (const [carpeta, dias] of CARPETAS_CON_CADUCIDAD) {
    const base = join(raiz, carpeta);
    if (!existsSync(base)) continue;
    for (const nombre of readdirSync(base)) {
      const ruta = join(base, nombre);
      if (ahora - statSync(ruta).mtimeMs > dias * DIA) sumar(ruta);
    }
  }
  const temporal = join(raiz, '.temporal');
  if (existsSync(temporal)) {
    for (const nombre of readdirSync(temporal)) {
      const ruta = join(temporal, nombre);
      if (LOGS_SUELTOS.test(rel(ruta)) && ahora - statSync(ruta).mtimeMs > DIA) sumar(ruta);
    }
  }
  const caches = [];
  for (const c of CARPETAS_DE_CODIGO) if (existsSync(join(raiz, c))) buscarPycache(join(raiz, c), caches);
  caches.forEach((c) => sumar(c));
  return lista;
}

/** Borra la basura (o solo la cuenta con `simular`). Rechaza lo que no esté en la lista permitida. */
export function limpiar(raiz, { simular = false, ahora = Date.now() } = {}) {
  let liberados = 0;
  const borrados = [];
  for (const { rel, bytes, vaciar } of candidatos(raiz, ahora)) {
    const ruta = join(raiz, rel);
    if (!esBorrable(rel) || !dentroDeReal(ruta, raiz)) continue; // defensa extra: nunca fuera de la lista
    if (!simular) {
      rmSync(ruta, { recursive: true, force: true }); // sabotaje-ignorar: equivalente, la ruta existe (acaba de listarse)
      if (vaciar) mkdirSync(ruta, { recursive: true }); // sabotaje-ignorar: equivalente, el padre `.temporal` existe
    }
    liberados += bytes;
    borrados.push(rel);
  }
  return { liberados, borrados };
}

const aMB = (bytes) => (bytes / 1024 / 1024).toFixed(1);

const esPrincipal = process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1];
if (esPrincipal) {
  const raiz = join(dirname(fileURLToPath(import.meta.url)), '..');
  const simular = process.argv.includes('--simular');
  const { liberados, borrados } = limpiar(raiz, { simular });
  console.log(`${simular ? 'Se liberarían' : 'Liberados'} ${aMB(liberados)} MB en ${borrados.length} elemento(s).`);
  if (!simular && borrados.length) {
    mkdirSync(join(raiz, '.temporal', 'metricas'), { recursive: true });
    const registro = { fecha: new Date().toISOString().slice(0, 16).replace('T', ' '), mb: Number(aMB(liberados)), elementos: borrados.length };
    appendFileSync(join(raiz, '.temporal', 'metricas', 'limpieza.jsonl'), `${JSON.stringify(registro)}\n`);
  }
}
