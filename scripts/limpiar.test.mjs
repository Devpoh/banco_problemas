import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, truncateSync, utimesSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { after, test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { candidatos, esBorrable, limpiar } from './limpiar.mjs';

const BASE = join(dirname(fileURLToPath(import.meta.url)), '..', '.temporal', 'pruebas');
mkdirSync(BASE, { recursive: true });
const creados = [];
after(() => creados.forEach((c) => rmSync(c, { recursive: true, force: true })));

const DIA = 24 * 3600 * 1000;

function proyecto(archivos) {
  const raiz = mkdtempSync(join(BASE, 'limpiar-'));
  creados.push(raiz);
  for (const [ruta, texto] of Object.entries(archivos)) {
    mkdirSync(dirname(join(raiz, ruta)), { recursive: true });
    writeFileSync(join(raiz, ruta), texto);
  }
  return raiz;
}

const antiguo = (raiz, ruta, dias) => {
  const t = new Date(Date.now() - dias * DIA);
  utimesSync(join(raiz, ruta), t, t);
};

test('la carpeta del servidor en marcha no se toca, por vieja que sea: su log sigue abierto', () => {
  const raiz = proyecto({ '.temporal/servidor/servidor.log': 'x', '.temporal/servidor/tmp/a.bin': 'y' });
  antiguo(raiz, '.temporal/servidor/servidor.log', 365);
  antiguo(raiz, '.temporal/servidor/tmp/a.bin', 365);
  assert.deepEqual(limpiar(raiz).borrados, []);
  assert.equal(existsSync(join(raiz, '.temporal/servidor/servidor.log')), true);
  assert.equal(existsSync(join(raiz, '.temporal/servidor/tmp/a.bin')), true);
});

test('esBorrable solo acepta .temporal/ y los __pycache__ del código', () => {
  assert.equal(esBorrable('.temporal/sabotaje'), true);
  assert.equal(esBorrable('.temporal/'), false);
  assert.equal(esBorrable('banco/problemas/__pycache__'), true);
  assert.equal(esBorrable('datos/historial.db'), false);
  assert.equal(esBorrable('modelos/hf/modelo.bin'), false);
  assert.equal(esBorrable('banco/problemas/limpiador.py'), false);
  assert.equal(esBorrable('.git/objects'), false);
  assert.equal(esBorrable('.temporal/../datos/x'), false);
  assert.equal(esBorrable('.venv/Lib/__pycache__'), false);
});

test('borra la basura regenerable y cuenta los bytes liberados', () => {
  const raiz = proyecto({
    '.temporal/sabotaje/copia-0/x.py': 'x'.repeat(1000),
    '.temporal/pytest-tmp/a.txt': 'y'.repeat(500),
    '.temporal/.coverage': 'z'.repeat(100),
    'banco/problemas/__pycache__/m.pyc': 'p'.repeat(50),
  });
  const { liberados, borrados } = limpiar(raiz);
  assert.equal(liberados, 1650);
  assert.deepEqual(borrados.sort(), ['.temporal/.coverage', '.temporal/pytest-tmp', '.temporal/sabotaje', 'banco/problemas/__pycache__']);
  assert.equal(existsSync(join(raiz, '.temporal', 'sabotaje')), false);
  assert.equal(existsSync(join(raiz, 'banco', 'problemas', '__pycache__')), false);
});

test('NUNCA toca el código, los datos, los modelos, los respaldos ni git', () => {
  const protegidos = {
    'banco/problemas/limpiador.py': 'codigo',
    'pruebas/problemas/datos.txt': 'datos',
    'datos/historial.db': 'historial',
    'datos/audio/orden.wav': 'audio',
    'modelos/hf/modelo.bin': 'modelo',
    'docs/mapa/estado.md': 'estado',
    '.claude/settings.json': '{}',
    '.git/HEAD': 'ref',
    '.venv/Lib/__pycache__/x.pyc': 'venv',
    '.temporal/sabotaje/x.py': 'basura',
  };
  const raiz = proyecto(protegidos);
  limpiar(raiz);
  for (const ruta of Object.keys(protegidos).filter((r) => !r.startsWith('.temporal/'))) {
    assert.equal(existsSync(join(raiz, ruta)), true, `se borró ${ruta}`);
  }
  assert.equal(existsSync(join(raiz, '.temporal', 'sabotaje')), false);
});

test('simular cuenta sin borrar', () => {
  const raiz = proyecto({ '.temporal/sabotaje/x.py': 'x'.repeat(200) });
  const { liberados, borrados } = limpiar(raiz, { simular: true });
  assert.equal(liberados, 200);
  assert.deepEqual(borrados, ['.temporal/sabotaje']);
  assert.equal(existsSync(join(raiz, '.temporal', 'sabotaje', 'x.py')), true);
});

test('los logs solo caducan a los 14 días y los sueltos a 1 día; el borde cuenta', () => {
  const raiz = proyecto({
    '.temporal/logs/viejo.log': 'v', '.temporal/logs/justo.log': 'j', '.temporal/logs/nuevo.log': 'n',
    '.temporal/suelto-viejo.log': 's', '.temporal/suelto-nuevo.log': 't', '.temporal/metricas/verificar.json': '{}',
  });
  antiguo(raiz, '.temporal/logs/viejo.log', 15);
  antiguo(raiz, '.temporal/logs/justo.log', 13.9);
  antiguo(raiz, '.temporal/suelto-viejo.log', 2);
  limpiar(raiz);
  assert.equal(existsSync(join(raiz, '.temporal/logs/viejo.log')), false);
  assert.equal(existsSync(join(raiz, '.temporal/logs/justo.log')), true);
  assert.equal(existsSync(join(raiz, '.temporal/logs/nuevo.log')), true);
  assert.equal(existsSync(join(raiz, '.temporal/suelto-viejo.log')), false);
  assert.equal(existsSync(join(raiz, '.temporal/suelto-nuevo.log')), true);
  assert.equal(existsSync(join(raiz, '.temporal/metricas/verificar.json')), true);
});

test('.temporal/tmp se vacía pero la carpeta se recrea (TEMP apunta a ella)', () => {
  const raiz = proyecto({ '.temporal/tmp/x.txt': 'x' });
  limpiar(raiz);
  assert.equal(existsSync(join(raiz, '.temporal', 'tmp')), true);
  assert.equal(existsSync(join(raiz, '.temporal', 'tmp', 'x.txt')), false);
});

test('un enlace dentro de la basura que apunta a datos NO borra lo de datos', () => {
  const raiz = proyecto({ 'datos/historial.db': 'historial', '.temporal/sabotaje/x.py': 'x' });
  symlinkSync(join(raiz, 'datos'), join(raiz, '.temporal', 'sabotaje', 'enlace'), 'junction');
  limpiar(raiz);
  assert.equal(existsSync(join(raiz, 'datos', 'historial.db')), true);
  assert.equal(existsSync(join(raiz, '.temporal', 'sabotaje')), false);
});

test('sin nada que limpiar no hay candidatos', () => {
  assert.deepEqual(candidatos(proyecto({ 'banco/x.py': 'x' })), []);
});

test('el borde exacto: 14 días y 1 día no caducan, un milisegundo más sí', () => {
  const raiz = proyecto({ '.temporal/logs/a.log': 'a', '.temporal/b.log': 'b' });
  const ahora = 1_700_000_000_000;
  const fijar = (ruta, edad) => utimesSync(join(raiz, ruta), new Date(ahora - edad), new Date(ahora - edad));
  fijar('.temporal/logs/a.log', 14 * DIA);
  fijar('.temporal/b.log', DIA);
  assert.deepEqual(candidatos(raiz, ahora), []);
  assert.equal(candidatos(raiz, ahora + 1).length, 2);
});

test('no entra en .venv ni node_modules buscando __pycache__', () => {
  const raiz = proyecto({
    'banco/.venv/__pycache__/x.pyc': 'x', 'banco/node_modules/__pycache__/y.pyc': 'y', 'banco/a/__pycache__/z.pyc': 'z',
  });
  assert.deepEqual(candidatos(raiz).map((c) => c.rel), ['banco/a/__pycache__']);
});

test('un candidato fuera de la lista permitida se rechaza aunque exista', () => {
  const raiz = proyecto({ '.temporal/sabotaje/x.py': 'x' });
  const fuera = proyecto({ 'dato.txt': 'importante' });
  rmSync(join(raiz, '.temporal', 'sabotaje'), { recursive: true });
  symlinkSync(fuera, join(raiz, '.temporal', 'sabotaje'), 'junction');
  const { borrados } = limpiar(raiz);
  assert.deepEqual(borrados, []);
  assert.equal(existsSync(join(fuera, 'dato.txt')), true);
});

// Copia el script a un proyecto de juguete: su raíz es la carpeta de arriba de `scripts/`.
function correr(archivos, args = [], antes = () => {}) {
  const raiz = proyecto(archivos);
  antes(raiz);
  mkdirSync(join(raiz, 'scripts'), { recursive: true });
  for (const f of ['limpiar.mjs', 'rutasPermitidas.mjs', 'utilidadesArchivos.mjs']) {
    copyFileSync(join(dirname(fileURLToPath(import.meta.url)), f), join(raiz, 'scripts', f));
  }
  const r = spawnSync(process.execPath, [join(raiz, 'scripts', 'limpiar.mjs'), ...args], { encoding: 'utf8' });
  return { raiz, r, jsonl: join(raiz, '.temporal', 'metricas', 'limpieza.jsonl') };
}

function archivoGrande(raiz, ruta, mb) {
  mkdirSync(dirname(join(raiz, ruta)), { recursive: true });
  writeFileSync(join(raiz, ruta), '');
  truncateSync(join(raiz, ruta), mb * 1024 * 1024);
}

test('línea de órdenes: informa los MB, borra y anota la fecha en limpieza.jsonl', () => {
  const { raiz, r, jsonl } = correr({}, [], (dir) => archivoGrande(dir, '.temporal/sabotaje/grande.bin', 100));
  assert.equal(r.status, 0, r.stderr);
  assert.equal(r.stdout.trim(), 'Liberados 100.0 MB en 1 elemento(s).');
  assert.equal(existsSync(join(raiz, '.temporal', 'sabotaje')), false);
  const linea = JSON.parse(readFileSync(jsonl, 'utf8'));
  assert.match(linea.fecha, /^\d{4}-\d\d-\d\d \d\d:\d\d$/);
  assert.equal(linea.mb, 100);
  assert.equal(linea.elementos, 1);
});

test('línea de órdenes: crea .temporal/metricas aunque .temporal no exista antes', () => {
  const { raiz, r, jsonl } = correr({ 'banco/__pycache__/m.pyc': 'p' });
  assert.equal(r.status, 0, r.stderr);
  assert.equal(existsSync(jsonl), true);
  assert.equal(existsSync(join(raiz, 'banco', '__pycache__')), false);
});

test('línea de órdenes: --simular cuenta sin borrar ni anotar métricas', () => {
  const { raiz, r, jsonl } = correr({ '.temporal/sabotaje/x.py': 'x' }, ['--simular']);
  assert.match(r.stdout, /^Se liberarían 0\.0 MB en 1 elemento\(s\)\./);
  assert.equal(existsSync(join(raiz, '.temporal', 'sabotaje', 'x.py')), true);
  assert.equal(existsSync(jsonl), false);
});

test('línea de órdenes: sin nada que limpiar no anota métricas', () => {
  const { r, jsonl } = correr({ 'banco/x.py': 'x' });
  assert.match(r.stdout, /^Liberados 0\.0 MB en 0 elemento\(s\)\./);
  assert.equal(existsSync(jsonl), false);
});

test('importar limpiar.mjs no ejecuta la limpieza', () => {
  const raiz = proyecto({ '.temporal/sabotaje/x.py': 'x' });
  mkdirSync(join(raiz, 'scripts'));
  for (const f of ['limpiar.mjs', 'rutasPermitidas.mjs', 'utilidadesArchivos.mjs']) {
    copyFileSync(join(dirname(fileURLToPath(import.meta.url)), f), join(raiz, 'scripts', f));
  }
  const url = pathToFileURL(join(raiz, 'scripts', 'limpiar.mjs')).href;
  const r = spawnSync(process.execPath, ['--input-type=module', '-e', `await import(${JSON.stringify(url)})`], { encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
  assert.equal(r.stdout, '');
  assert.equal(existsSync(join(raiz, '.temporal', 'sabotaje', 'x.py')), true);
});

test('importarlo desde otro programa no limpia nada: solo limpia si se ejecuta él', () => {
  const raiz = proyecto({});
  const importador = join(raiz, 'importa.mjs');
  writeFileSync(importador, `import ${JSON.stringify(pathToFileURL(join(dirname(fileURLToPath(import.meta.url)), 'limpiar.mjs')).href)};\n`);
  const r = spawnSync(process.execPath, [importador], { encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
  assert.equal(r.stdout, '');
});
