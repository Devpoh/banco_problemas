import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { after, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { leerEstado, recoger, resumen } from './resumenInicio.mjs';

const RAIZ = join(dirname(fileURLToPath(import.meta.url)), '..');
const BASE = join(RAIZ, '.temporal', 'pruebas');
mkdirSync(BASE, { recursive: true });
const creados = [];
after(() => creados.forEach((c) => rmSync(c, { recursive: true, force: true })));

test('leerEstado toma solo las claves conocidas y la primera aparición de cada una', () => {
  const texto = '# Estado\nmodo: automatico\nfase: 0 — laboratorio\nmodelo: Sonnet 5.5 · high\nmodo: otro\nroto: x\n';
  assert.deepEqual(leerEstado(texto), { modo: 'automatico', fase: '0 — laboratorio', modelo: 'Sonnet 5.5 · high' });
});

test('el resumen incluye todo lo que hay y omite lo que falta', () => {
  const completo = resumen({
    estado: { modo: 'automatico', fase: '0', modelo: 'Sonnet 5.5 · high', siguiente: 'paso 5' },
    rama: 'fase-00', commit: 'abc1234 feat: x', sinCommit: 2,
    verificar: { resultado: 'verde', fecha: '2026-11-18' },
  });
  for (const trozo of ['Modo: automatico · Fase: 0', 'Sonnet 5.5 · high', 'Siguiente: paso 5', 'rama fase-00', '2 archivo(s) sin commit', 'verde (2026-11-18)']) {
    assert.ok(completo.includes(trozo), trozo);
  }
  const vacio = resumen({});
  assert.ok(!vacio.includes('Modo:') && !vacio.includes('Git:'));
  assert.ok(vacio.includes('docs/mapa/estado.md'));
});

test('recoger en una carpeta que no es un repositorio no lanza y devuelve lo que pueda', () => {
  const carpeta = mkdtempSync(join(BASE, 'inicio-'));
  creados.push(carpeta);
  const datos = recoger(carpeta);
  assert.deepEqual(datos.estado, {});
  assert.equal(datos.verificar, undefined);
});

test('el hook alEmpezar devuelve el resumen como JSON de SessionStart y un estado roto no lo rompe', () => {
  const carpeta = mkdtempSync(join(BASE, 'inicio-'));
  creados.push(carpeta);
  mkdirSync(join(carpeta, 'docs', 'mapa'), { recursive: true });
  writeFileSync(join(carpeta, 'docs', 'mapa', 'estado.md'), 'modo: automatico\nfase: 0\n');
  mkdirSync(join(carpeta, '.temporal', 'metricas'), { recursive: true });
  writeFileSync(join(carpeta, '.temporal', 'metricas', 'verificar.json'), '{esto no es json');
  const r = spawnSync(process.execPath, [join(RAIZ, '.claude', 'hooks', 'alEmpezar.mjs')], {
    encoding: 'utf8', env: { ...process.env, CLAUDE_PROJECT_DIR: carpeta },
  });
  assert.equal(r.status, 0);
  const s = JSON.parse(r.stdout).hookSpecificOutput;
  assert.equal(s.hookEventName, 'SessionStart');
  assert.match(s.additionalContext, /Modo: automatico · Fase: 0/);
  assert.ok(!s.additionalContext.includes('Último verificar'));
});

test('con solo el modo o solo la fase, la otra mitad sale como "?"', () => {
  assert.match(resumen({ estado: { modo: 'automatico' } }), /Modo: automatico · Fase: \?/);
  assert.match(resumen({ estado: { fase: '0' } }), /Modo: \? · Fase: 0/);
});

function git(carpeta, ...args) {
  const r = spawnSync('git', ['-c', 'user.name=t', '-c', 'user.email=t@t', ...args], { cwd: carpeta, encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
}

test('recoger en un repositorio de juguete da rama, último commit y archivos sin commit', () => {
  const carpeta = mkdtempSync(join(BASE, 'inicio-'));
  creados.push(carpeta);
  git(carpeta, 'init', '-b', 'fase-x');
  writeFileSync(join(carpeta, 'a.txt'), 'a');
  git(carpeta, 'add', 'a.txt');
  git(carpeta, 'commit', '-m', 'feat: primero');
  writeFileSync(join(carpeta, 'b.txt'), 'b');
  writeFileSync(join(carpeta, 'c.txt'), 'c');
  const datos = recoger(carpeta);
  assert.equal(datos.rama, 'fase-x');
  assert.match(datos.commit, /^[0-9a-f]+ feat: primero$/);
  assert.equal(datos.sinCommit, 2);
});

test('fuera de un repositorio la rama, el commit y los archivos sin commit quedan sin definir', () => {
  const carpeta = mkdtempSync(join(BASE, 'inicio-'));
  creados.push(carpeta);
  const previo = process.env.GIT_CEILING_DIRECTORIES;
  process.env.GIT_CEILING_DIRECTORIES = BASE; // que git no suba hasta el repositorio del proyecto
  try {
    const datos = recoger(carpeta);
    assert.equal(datos.rama, undefined);
    assert.equal(datos.commit, undefined);
    assert.equal(datos.sinCommit, undefined);
  } finally {
    if (previo === undefined) delete process.env.GIT_CEILING_DIRECTORIES;
    else process.env.GIT_CEILING_DIRECTORIES = previo;
  }
});
