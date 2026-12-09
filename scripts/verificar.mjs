#!/usr/bin/env node
// Verificación completa (Windows y Linux): guardián, tests de scripts, ruff, mypy, Django y pytest.
// Corre todo aunque algo falle, para ver todos los rojos de una vez; sale con 1 si hubo alguno.
// Presupuesto: completa < 120 s, rápida < 30 s. Uso: node scripts/verificar.mjs [--rapido]
// `--rapido` (para cada paso): todo lo estático sobre el proyecto entero y los tests solo de lo
// tocado; si se tocó algo compartido, completa. Al cerrar la fase, siempre completa.
// Escribe `.temporal/metricas/verificar.json` (lo lee el hook de inicio) y una línea por corrida
// en `.temporal/metricas/verificar.jsonl` (lo lee el medidor).
import { execFileSync, spawnSync } from 'node:child_process';
import { appendFileSync, existsSync, mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const RAIZ = join(dirname(fileURLToPath(import.meta.url)), '..');
const METRICAS = join(RAIZ, '.temporal', 'metricas');
export const PRESUPUESTO_COMPLETA = 120;
export const PRESUPUESTO_RAPIDA = 30;
const LINEAS_DE_ERROR = 40;

/** Las últimas `n` líneas no vacías de una salida, para no inundar la consola. */
export function cola(texto, n = LINEAS_DE_ERROR) {
  return texto.split(/\r?\n/).filter((l) => l.trim()).slice(-n).join('\n');
}

// Lo que usa mucho de lo demás: tocarlo pide la verificación completa.
const COMPARTIDO = [
  /^config\//,
  /^banco\/[a-z_]+\/models\.py$/,
  /^pruebas\/conftest\.py$/,
  /^(pyproject\.toml|requirements[^/]*\.txt)$/,
  /^scripts\/(verificar|utilidadesArchivos)\.mjs$/,
];

/**
 * Qué corre `--rapido` según los archivos cambiados (rutas desde la raíz, con /):
 * `completo` si se tocó algo compartido; si no, las piezas de `banco/` tocadas (sus pruebas están
 * en `pruebas/<pieza>/`) y los tests de scripts solo si cambió `scripts/` o `.claude/`.
 */
export function planRapido(cambiados) {
  const lista = [...cambiados];
  const piezas = new Set();
  for (const ruta of lista) {
    const pieza = /^(?:banco|pruebas)\/([a-z_]+)\//.exec(ruta)?.[1];
    if (pieza) piezas.add(pieza);
    // Los scripts de Python tienen sus pruebas en pruebas/scripts/.
    if (/^scripts\/[^/]+\.py$/.test(ruta)) piezas.add('scripts');
  }
  return {
    completo: lista.some((ruta) => COMPARTIDO.some((patron) => patron.test(ruta))),
    piezas: [...piezas].sort(),
    scripts: lista.some((r) => /^(scripts|\.claude)\//.test(r)),
    python: lista.some((r) => r.endsWith('.py')),
  };
}

function archivosCambiados() {
  const git = (a) => execFileSync('git', a, { cwd: RAIZ, encoding: 'utf8' }).split('\n').filter(Boolean);
  return new Set([...git(['diff', '--name-only', 'HEAD']), ...git(['ls-files', '--others', '--exclude-standard'])]);
}

export function pythonDelVenv(raiz = RAIZ) {
  const windows = join(raiz, '.venv', 'Scripts', 'python.exe');
  return existsSync(windows) ? windows : join(raiz, '.venv', 'bin', 'python');
}

function ejecutar(orden, args, cwd = RAIZ) {
  const r = spawnSync(orden, args, { cwd, encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
  const salida = `${r.stdout ?? ''}${r.stderr ?? ''}${r.error ? String(r.error) : ''}`;
  return { ok: r.status === 0, estado: r.status, salida };
}

/** Un paso que `--rapido` no necesita: verde, con su motivo a la vista. */
const omitido = (motivo) => () => ({ ok: true, salida: '', omitido: motivo });

const TIENE_PYTHON = (carpeta) => existsSync(join(RAIZ, carpeta));

/** Sin `plan`, la verificación completa; con él (`--rapido`), los tests solo de lo tocado. */
function pasos(plan = null) {
  const py = pythonDelVenv();
  const nodo = process.execPath;
  const carpetasPy = ['banco', 'config', 'pruebas', 'scripts'].filter(TIENE_PYTHON);
  const objetivosPytest = plan ? plan.piezas.map((p) => `pruebas/${p}`).filter(TIENE_PYTHON) : ['pruebas'];
  const hayPruebasPy = existsSync(join(RAIZ, 'pruebas'));
  const mypyObjetivos = ['banco'].filter(TIENE_PYTHON);
  const hayDjango = TIENE_PYTHON('manage.py');
  return [
    ['guardián del mapa', () => ejecutar(nodo, ['scripts/guardian.mjs'])],
    ['tests de scripts (node)', plan && !plan.scripts ? omitido('scripts y .claude no cambiaron') : () => ejecutar(nodo, ['--test', 'scripts/*.test.mjs'])],
    ['ruff: lint', () => ejecutar(py, ['-m', 'ruff', 'check', ...carpetasPy])],
    ['ruff: formato', () => ejecutar(py, ['-m', 'ruff', 'format', '--check', ...carpetasPy])],
    ['mypy estricto (banco)', !mypyObjetivos.length || (plan && !plan.python) ? omitido('sin banco/ o sin Python tocado') : () => ejecutar(py, ['-m', 'mypy', ...mypyObjetivos])],
    ['django: check', hayDjango ? () => ejecutar(py, ['manage.py', 'check']) : omitido('Django aún no está instalado')],
    ['django: migraciones al día', hayDjango ? () => ejecutar(py, ['manage.py', 'makemigrations', '--check', '--dry-run']) : omitido('Django aún no está instalado')],
    ['pytest', !hayPruebasPy || (plan && !objetivosPytest.length) ? omitido('nada de Python que probar') : () => {
      const r = ejecutar(py, ['-m', 'pytest', ...objetivosPytest]);
      return r.estado === 5 ? { ok: true, salida: '', omitido: 'pytest no encontró pruebas' } : r; // 5 = sin pruebas
    }],
  ]; // prettier-ignore
}

function guardarMetricas(registro) {
  mkdirSync(METRICAS, { recursive: true });
  writeFileSync(join(METRICAS, 'verificar.json'), `${JSON.stringify(registro)}\n`);
  appendFileSync(join(METRICAS, 'verificar.jsonl'), `${JSON.stringify(registro)}\n`);
}

function principal(args) {
  let plan = args.includes('--rapido') ? planRapido(archivosCambiados()) : null;
  if (plan?.completo) {
    console.log('Rápido: se tocó algo compartido (config, modelos, dependencias…): verificación completa.');
    plan = null;
  }
  const inicio = Date.now();
  const rojos = [];
  const detalle = [];
  for (const [nombre, paso] of pasos(plan)) {
    const t = Date.now();
    const { ok, salida, omitido: motivo } = paso();
    if (motivo) {
      console.log(`omit ${nombre} (${motivo})`);
      continue;
    }
    const segundos = (Date.now() - t) / 1000;
    detalle.push({ paso: nombre, ok, segundos: Number(segundos.toFixed(1)) });
    console.log(`${ok ? 'ok  ' : 'ROJO'} ${nombre} (${segundos.toFixed(1)} s)`);
    if (!ok) {
      rojos.push(nombre);
      console.log(cola(salida));
    }
  }
  const total = (Date.now() - inicio) / 1000;
  const presupuesto = plan ? PRESUPUESTO_RAPIDA : PRESUPUESTO_COMPLETA;
  console.log(`\nTotal: ${total.toFixed(0)} s (presupuesto ${presupuesto} s${plan ? ', rápida: al cerrar la fase, la completa' : ''})`);
  if (total > presupuesto) console.log('AVISO: se pasó del presupuesto; hay que investigar.');
  console.log(rojos.length ? `RESULTADO: ${rojos.length} en rojo: ${rojos.join(', ')}` : 'RESULTADO: todo en verde');
  guardarMetricas({
    fecha: new Date().toISOString().slice(0, 16).replace('T', ' '),
    modo: plan ? 'rapida' : 'completa',
    resultado: rojos.length ? `rojo (${rojos.length})` : 'verde',
    segundos: Number(total.toFixed(1)),
    pasos: detalle,
  });
  return rojos.length ? 1 : 0;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) process.exit(principal(process.argv.slice(2)));
