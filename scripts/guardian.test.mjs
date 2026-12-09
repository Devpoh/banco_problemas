import assert from 'node:assert/strict';
import { copyFileSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { dirname, join } from 'node:path';
import { after, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { informe, revisar } from './guardian.mjs';

// Los proyectos de prueba se crean en .temporal/ del repo: nada va al disco C.
const BASE = join(dirname(fileURLToPath(import.meta.url)), '..', '.temporal', 'pruebas');
mkdirSync(BASE, { recursive: true });
const creados = [];
after(() => creados.forEach((c) => rmSync(c, { recursive: true, force: true })));

function proyecto(archivos) {
  const raiz = mkdtempSync(join(BASE, 'guardian-'));
  creados.push(raiz);
  for (const [ruta, texto] of Object.entries(archivos)) {
    mkdirSync(dirname(join(raiz, ruta)), { recursive: true });
    writeFileSync(join(raiz, ruta), texto);
  }
  return raiz;
}

// Índice que enlaza el mapa `a.md` de los proyectos de prueba (todo mapa debe estar en el índice).
const INDICE = '- `docs/mapa/a.md` — mapa de prueba\n';
const lineas = (n) => 'x\n'.repeat(n);
const sinErrores = (e) => Object.values(e).every((l) => l.length === 0);

test('un proyecto bien mapeado no da errores', () => {
  const raiz = proyecto({
    'docs/mapa/00-indice.md': '# Índice\n- `docs/mapa/scripts.md` — scripts\n',
    'docs/mapa/scripts.md': '- `scripts/a.mjs` — hace algo\n',
    'scripts/a.mjs': 'export {};\n',
    'scripts/a.test.mjs': '// los tests no necesitan entrada\n',
  });
  assert.ok(sinErrores(revisar(raiz)));
});

test('un archivo sin entrada en el mapa se señala', () => {
  const raiz = proyecto({ 'docs/mapa/00-indice.md': '#\n', 'scripts/huerfano.mjs': '\n' });
  assert.deepEqual(revisar(raiz).sinMapa, ['scripts/huerfano.mjs']);
});

test('una entrada que apunta a algo inexistente se señala con su línea', () => {
  const raiz = proyecto({ 'docs/mapa/a.md': '# A\n- `scripts/no-existe.mjs` — nada\n' });
  assert.deepEqual(revisar(raiz).rotas, ['docs/mapa/a.md:2 → `scripts/no-existe.mjs` no existe']);
});

test('lo marcado (pendiente) no cuenta como entrada rota', () => {
  const raiz = proyecto({ 'docs/mapa/a.md': '- `scripts/futuro.mjs` — luego (pendiente)\n' });
  assert.deepEqual(revisar(raiz).rotas, []);
});

test('una carpeta sin la marca (externo) es válida pero no tapa lo que hay dentro', () => {
  const raiz = proyecto({
    'docs/mapa/00-indice.md': INDICE,
    'docs/mapa/a.md': '- `scripts/` — scripts del proyecto\n',
    'scripts/huerfano.mjs': '\n',
  });
  const errores = revisar(raiz);
  assert.deepEqual(errores.rotas, []);
  assert.deepEqual(errores.sinMapa, ['scripts/huerfano.mjs']);
});

test('una carpeta marcada (externo) cubre todo lo que hay dentro', () => {
  const raiz = proyecto({
    'docs/mapa/00-indice.md': INDICE,
    'docs/mapa/a.md': '- `.claude/skills/externa/` — skill copiada (externo)\n',
    '.claude/skills/externa/uno.md': '\n',
    '.claude/skills/externa/sub/dos.md': '\n',
  });
  assert.deepEqual(revisar(raiz).sinMapa, []);
});

test('un archivo de 601 líneas falla y uno de 600 no', () => {
  const raiz = proyecto({
    'docs/mapa/a.md': '- `scripts/justo.mjs` — 600\n- `scripts/largo.mjs` — 601\n',
    'scripts/justo.mjs': lineas(600),
    'scripts/largo.mjs': lineas(601),
  });
  assert.deepEqual(revisar(raiz).largos, ['scripts/largo.mjs (601 líneas)']);
});

test('las migraciones pueden ser largas y no necesitan entrada en el mapa', () => {
  const raiz = proyecto({
    'docs/mapa/00-indice.md': '#\n',
    'banco/problemas/migrations/0001_initial.py': lineas(900),
  });
  assert.ok(sinErrores(revisar(raiz)));
});

test('los mapas tienen su propio tope: índice 120, mapa 200, pieza 80, raíz 150', () => {
  const raiz = proyecto({
    'CLAUDE.md': lineas(151),
    'docs/mapa/00-indice.md': lineas(121),
    'docs/mapa/grande.md': lineas(201),
    'docs/mapa/justo.md': lineas(200),
    'banco/cuentas/__init__.py': '',
    'banco/cuentas/CLAUDE.md': `- \`banco/cuentas/__init__.py\` — pieza\n${lineas(80)}`,
  });
  assert.deepEqual(revisar(raiz).mapasLargos.sort(), [
    'CLAUDE.md (151 líneas, máximo 150)',
    'banco/cuentas/CLAUDE.md (81 líneas, máximo 80)',
    'docs/mapa/00-indice.md (121 líneas, máximo 120)',
    'docs/mapa/grande.md (201 líneas, máximo 200)',
  ]);
});

test('un subpaquete de banco/ sin CLAUDE.md está incompleto; una carpeta sin __init__.py no es pieza', () => {
  const raiz = proyecto({
    'docs/mapa/a.md': '- `banco/problemas/__init__.py` — pieza\n- `banco/notas/x.md` — no es paquete\n',
    'banco/problemas/__init__.py': '',
    'banco/notas/x.md': '\n',
  });
  assert.deepEqual(revisar(raiz).piezas, ['banco/problemas no tiene CLAUDE.md']);
});

test('banco/memoria es una pieza real (se revisa), .claude/memoria no (se ignora)', () => {
  const raiz = proyecto({
    'docs/mapa/00-indice.md': '#\n',
    'banco/memoria/__init__.py': '',
    '.claude/memoria/notas.md': lineas(5000),
  });
  const errores = revisar(raiz);
  assert.deepEqual(errores.piezas, ['banco/memoria no tiene CLAUDE.md']);
  assert.deepEqual(errores.largos, []);
});

test('lo que hay en carpetas ignoradas no se revisa', () => {
  const raiz = proyecto({
    'docs/mapa/00-indice.md': '#\n',
    'node_modules/x/index.js': lineas(5000),
    '.venv/lib/y.py': lineas(5000),
    '.temporal/z.txt': lineas(5000),
    'media/adjuntos/leeme.txt': lineas(5000),
    'datos/historial.txt': lineas(5000),
  });
  assert.ok(sinErrores(revisar(raiz)));
});

test('una entrada que es un comando o una plantilla no se toma por una ruta', () => {
  const raiz = proyecto({
    'docs/mapa/a.md': '- `npm run verificar` — comando\n- `scripts/<nombre>.mjs` — plantilla\n- `scripts/*.test.mjs` — glob\n',
  });
  assert.deepEqual(revisar(raiz).rotas, []);
});

test('informe solo muestra los tipos de error que tienen algo, con su título', () => {
  const texto = informe({ sinMapa: [], rotas: ['docs/mapa/a.md:2 → `x` no existe'], piezas: [], largos: [], mapasLargos: [] });
  assert.match(texto, /Entradas del mapa que apuntan a algo que no existe/);
  assert.match(texto, /  - docs\/mapa\/a\.md:2/);
  assert.doesNotMatch(texto, /sin entrada/);
  assert.equal(informe({ sinMapa: [], rotas: [], piezas: [], largos: [], mapasLargos: [] }), '');
});

function conGuardian(archivosExtra = {}) {
  const raiz = proyecto({
    'docs/mapa/00-indice.md': '- `docs/mapa/a.md` — mapa\n',
    'docs/mapa/a.md': '- `scripts/guardian.mjs` — g\n- `scripts/utilidadesArchivos.mjs` — u\n',
    ...archivosExtra,
  });
  const scripts = dirname(fileURLToPath(import.meta.url));
  mkdirSync(join(raiz, 'scripts'), { recursive: true });
  for (const f of ['guardian.mjs', 'utilidadesArchivos.mjs']) copyFileSync(join(scripts, f), join(raiz, 'scripts', f));
  return raiz;
}

const correrGuardian = (raiz, ...args) =>
  spawnSync(process.execPath, [join(raiz, 'scripts', 'guardian.mjs'), ...args], { encoding: 'utf8' });

test('por línea de órdenes: en orden calla (y con --detalle lo dice) y sale con 0', () => {
  const raiz = conGuardian();
  mkdirSync(join(raiz, 'scripts'), { recursive: true });
  const callado = correrGuardian(raiz);
  assert.deepEqual([callado.status, callado.stdout, callado.stderr], [0, '', '']);
  const detalle = correrGuardian(raiz, '--detalle');
  assert.equal(detalle.status, 0);
  assert.equal(detalle.stdout, 'Guardián: mapa y archivos en orden.\n');
});

test('por línea de órdenes: con problemas sale con 1 y cuenta cuántos hay', () => {
  const raiz = conGuardian({ 'scripts/huerfano.mjs': 'x\n', 'scripts/otro.mjs': 'x\n' });
  const r = correrGuardian(raiz);
  assert.equal(r.status, 1);
  assert.match(r.stderr, /Guardián: 2 problema\(s\)\./);
  assert.match(r.stderr, /scripts\/huerfano\.mjs/);
  assert.equal(r.stdout, '');
  const uno = correrGuardian(conGuardian({ 'scripts/huerfano.mjs': 'x\n' }));
  assert.match(uno.stderr, /Guardián: 1 problema\(s\)\./);
});

test('una carpeta de banco/ sin Python pero con CLAUDE.md es pieza: su CLAUDE.md mapea sus archivos', () => {
  const raiz = proyecto({
    'docs/mapa/00-indice.md': INDICE,
    'docs/mapa/a.md': '- `banco/avisos/CLAUDE.md` — avisos\n',
    'banco/avisos/CLAUDE.md': '- `banco/avisos/motor.mjs` — motor\n',
    'banco/avisos/motor.mjs': '\n',
    'banco/avisos/suelto.mjs': '\n',
  });
  const errores = revisar(raiz);
  assert.deepEqual(errores.sinMapa, ['banco/avisos/suelto.mjs']);
  assert.deepEqual(errores.piezas, []);
});
