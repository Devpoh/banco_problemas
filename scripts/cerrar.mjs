#!/usr/bin/env node
// Un solo comando para cerrar un paso o una fase: menos llamadas y menos tokens que encadenar
// cada herramienta a mano. Salida corta: ~6 líneas, con la línea del commit.
//   node scripts/cerrar.mjs paso   → formato de lo cambiado, verificar --rapido, sabotaje de la
//                                    lógica crítica tocada, limpieza de basura
//   node scripts/cerrar.mjs fase [--desde <rama anterior>] → verificar completo (se salta si nada
//                                    cambió desde el último verde), sabotaje desde la rama anterior,
//                                    respaldo comprobado, limpieza y métricas
import { execFileSync, spawnSync } from 'node:child_process';
import { appendFileSync, existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { limpiar } from './limpiar.mjs';
import { pythonDelVenv } from './verificar.mjs';

const RAIZ = join(dirname(fileURLToPath(import.meta.url)), '..');
const METRICAS = join(RAIZ, '.temporal', 'metricas');
export const CARPETA_RESPALDOS = 'D:\\Respaldos\\Banco-de-problemas';
export const HILOS_DEL_SABOTAJE = 3;
/** Módulos puros que se sabotean en cada paso. El resto de lo saboteable va al cerrar la fase. */
export const LOGICA_CRITICA = ['flujo', 'permisos', 'validadores'];
export const TOPE_RESPALDOS = 5;
const MAX_VIVOS_A_MOSTRAR = 15;

/** Qué hace el cierre de un paso según lo cambiado (rutas con /). */
export function planPaso(cambiados) {
  const lista = [...cambiados];
  const critica = new RegExp(`^(banco/.+/|pruebas/.+/test_)(${LOGICA_CRITICA.join('|')})\\.py$`);
  return {
    formatear: lista.filter((r) => r.endsWith('.py') && /^(banco|config|pruebas|scripts)\//.test(r)),
    sabotear: lista.some((r) => critica.test(r)),
  };
}

/** Solo lo que importa de una salida larga: líneas clave y, a lo sumo, `max` vivos. */
export function lineasClave(salida, max = MAX_VIVOS_A_MOSTRAR) {
  const lineas = salida.split(/\r?\n/);
  const vivos = lineas.filter((l) => l.startsWith('VIVO:'));
  const resto = lineas.filter((l) => /^(RESULTADO|ROJO|ANDAMIO ROTO|Total:)/.test(l));
  const extra = vivos.length > max ? [`… y ${vivos.length - max} vivo(s) más`] : [];
  return [...vivos.slice(0, max), ...extra, ...resto];
}

/** Nombre del archivo de respaldo: `banco-AAAA-MM-DD-HHMM-<rama>.bundle` (la rama sin barras). */
export function nombreRespaldo(fecha, rama) {
  const f = fecha.toISOString().slice(0, 16).replace('T', '-').replace(':', '');
  return `banco-${f}-${rama.replaceAll(/[^\w.-]/g, '_')}.bundle`;
}

/** Aviso al dueño si hay demasiados respaldos; solo avisa: todos están protegidos. */
export function avisoRespaldos(cuantos) {
  return cuantos > TOPE_RESPALDOS ? `; hay más de ${TOPE_RESPALDOS}: borrar los viejos pide tu «sí»` : '';
}

/** Cuántos vivos y detectados dice la línea RESULTADO del sabotaje. */
export function leerResultado(salida) {
  const m = /RESULTADO: (\d+) detectados, (\d+) vivos/.exec(salida);
  return m ? { detectados: Number(m[1]), vivos: Number(m[2]) } : null;
}

function git(...args) {
  return execFileSync('git', args, { cwd: RAIZ, encoding: 'utf8' });
}

function cambiadosAhora() {
  const lista = (a) => git(...a).split('\n').filter(Boolean);
  return new Set([...lista(['diff', '--name-only', 'HEAD']), ...lista(['ls-files', '--others', '--exclude-standard'])]);
}

function correr(orden, args) {
  const r = spawnSync(orden, args, { cwd: RAIZ, encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
  return { ok: r.status === 0, salida: `${r.stdout ?? ''}${r.stderr ?? ''}${r.error ?? ''}` };
}

const nodo = process.execPath;
const py = pythonDelVenv();
const decir = (...t) => console.log(...t);

function sabotear(args) {
  const r = correr(py, ['scripts/sabotaje.py', '--hilos', String(HILOS_DEL_SABOTAJE), ...args]);
  lineasClave(r.salida).forEach((l) => decir(`  ${l}`));
  return { ...r, resultado: leerResultado(r.salida) };
}

/** Suma los resultados de varios sabotajes; si alguno no terminó, cuenta como 1 vivo. */
export function sumarResultados(resultados) {
  return resultados.reduce((t, r) => ({ detectados: t.detectados + (r?.detectados ?? 0), vivos: t.vivos + (r ? r.vivos : 1) }), { detectados: 0, vivos: 0 });
}

/** Marca del estado exacto del árbol de trabajo: si no cambia, no se repite la verificación completa. */
export function huellaDelArbol() {
  const suma = createHash('sha256');
  suma.update(git('rev-parse', 'HEAD'));
  suma.update(git('status', '--porcelain'));
  suma.update(git('diff', 'HEAD'));
  return suma.digest('hex');
}

function respaldar(rama) {
  mkdirSync(CARPETA_RESPALDOS, { recursive: true });
  const destino = join(CARPETA_RESPALDOS, nombreRespaldo(new Date(), rama));
  const creado = correr('git', ['bundle', 'create', destino, '--all']);
  const valido = creado.ok && correr('git', ['bundle', 'verify', destino]).ok;
  const cuantos = readdirSync(CARPETA_RESPALDOS).filter((n) => n.endsWith('.bundle')).length;
  decir(`  respaldo ${valido ? 'verificado' : 'FALLÓ'}: ${destino} (${cuantos} en total${avisoRespaldos(cuantos)})`);
  return valido;
}

function cerrarPaso() {
  const plan = planPaso(cambiadosAhora());
  if (plan.formatear.length) {
    correr(py, ['-m', 'ruff', 'format', ...plan.formatear]);
    correr(py, ['-m', 'ruff', 'check', '--fix', '--quiet', ...plan.formatear]);
    decir(`formato: ${plan.formatear.length} archivo(s) de Python`);
  }
  const v = correr(nodo, ['scripts/verificar.mjs', '--rapido']);
  lineasClave(v.salida).forEach((l) => decir(l));
  let vivos = 0;
  let linea = '';
  const corridas = [];
  if (plan.sabotear) corridas.push(sabotear([...LOGICA_CRITICA, '--cambiados']));
  if (corridas.length) {
    const total = sumarResultados(corridas.map((c) => c.resultado));
    vivos = total.vivos;
    linea = corridas.every((c) => c.resultado) ? `sabotaje: ${total.detectados} detectados, ${total.vivos} vivos` : 'sabotaje: no terminó';
    if (corridas.some((c) => c.resultado && !c.ok && c.resultado.vivos === 0)) vivos = Math.max(vivos, 1);
  }
  const { liberados } = limpiar(RAIZ);
  decir(`limpieza: ${(liberados / 1024 / 1024).toFixed(1)} MB liberados`);
  const bien = v.ok && vivos === 0;
  decir(bien ? `PASO LISTO${linea ? ` · commit: «${linea}»` : ''}` : 'PASO CON PROBLEMAS: corrige antes del commit');
  return bien ? 0 : 1;
}

function cerrarFase(args) {
  const desde = args.includes('--desde') ? args[args.indexOf('--desde') + 1] : 'main';
  const rama = git('branch', '--show-current').trim();
  const huella = huellaDelArbol();
  const sello = join(METRICAS, 'ultimo-verde-completo.json');
  const previo = existsSync(sello) ? JSON.parse(readFileSync(sello, 'utf8')).huella : null;
  let verde = true;
  if (previo === huella) {
    decir('verificar completo: nada cambió desde el último verde, no se repite');
  } else {
    const v = correr(nodo, ['scripts/verificar.mjs']);
    lineasClave(v.salida).forEach((l) => decir(l));
    verde = v.ok;
    if (verde) writeFileSync(sello, `${JSON.stringify({ huella })}\n`);
  }
  const corridas = [sabotear(['--desde', desde])];
  const s = { resultado: sumarResultados(corridas.map((c) => c.resultado)) };
  const sinVivos = s.resultado.vivos === 0 && corridas.every((c) => c.ok);
  const respaldo = verde && sinVivos ? respaldar(rama) : false;
  const { liberados } = limpiar(RAIZ);
  decir(`limpieza: ${(liberados / 1024 / 1024).toFixed(1)} MB liberados`);
  const bien = verde && sinVivos && respaldo;
  mkdirSync(METRICAS, { recursive: true });
  appendFileSync(join(METRICAS, 'cierres.jsonl'), `${JSON.stringify({ fecha: new Date().toISOString(), rama, verde, vivos: s.resultado?.vivos ?? null, respaldo })}\n`);
  decir(bien ? 'FASE LISTA' : 'FASE CON PROBLEMAS: no se cierra');
  return bien ? 0 : 1;
}

const esPrincipal = process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1];
if (esPrincipal) {
  const [modo, ...resto] = process.argv.slice(2);
  if (modo === 'paso') process.exit(cerrarPaso());
  if (modo === 'fase') process.exit(cerrarFase(resto));
  console.error('Uso: node scripts/cerrar.mjs paso | fase [--desde <rama anterior>]');
  process.exit(2);
}
