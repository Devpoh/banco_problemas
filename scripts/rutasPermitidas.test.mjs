import assert from 'node:assert/strict';
import { existsSync, mkdirSync, mkdtempSync, rmSync, rmdirSync, symlinkSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { after, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { dentroDe, dentroDeReal, normalizarRuta, rutaReal } from './rutasPermitidas.mjs';

// Carpetas de prueba en .temporal/ del repo: nada va al disco C.
const BASE = join(dirname(fileURLToPath(import.meta.url)), '..', '.temporal', 'pruebas');
mkdirSync(BASE, { recursive: true });
const creados = [];
after(() => creados.forEach((c) => rmSync(c, { recursive: true, force: true })));

test('una ruta debajo de la carpeta está dentro, y la propia carpeta también', () => {
  assert.equal(dentroDe('/p/banco/a/b.txt', '/p/banco', false), true);
  assert.equal(dentroDe('/p/banco', '/p/banco/', false), true);
});

test('un prefijo con otro nombre no cuenta como dentro', () => {
  assert.equal(dentroDe('/p/banco-otro/x.txt', '/p/banco', false), false);
});

test('fuera de la carpeta es fuera, también subiendo con ..', () => {
  assert.equal(dentroDe('/tmp/x.txt', '/p/banco', false), false);
  assert.equal(dentroDe('/p/banco/../fuera.txt', '/p/banco', false), false);
});

test('en Windows no distingue mayúsculas, en Linux sí', () => {
  assert.equal(dentroDe('/P/Banco/x.txt', '/p/banco', true), true);
  assert.equal(dentroDe('/P/Banco/x.txt', '/p/banco', false), false);
});

function conEnlace() {
  const base = mkdtempSync(join(BASE, 'enlace-'));
  creados.push(base);
  const proyecto = join(base, 'proyecto');
  const fuera = join(base, 'fuera');
  mkdirSync(proyecto);
  mkdirSync(fuera);
  const enlace = join(proyecto, 'enlace');
  symlinkSync(fuera, enlace, 'junction');
  return { proyecto, fuera, enlace };
}

test('un enlace (junction) dentro del proyecto que apunta fuera NO cuenta como dentro', () => {
  const { proyecto, enlace } = conEnlace();
  const destino = join(enlace, 'x.txt');
  assert.equal(dentroDe(destino, proyecto), true, 'por texto parece dentro: ese es el agujero');
  assert.equal(dentroDeReal(destino, proyecto), false);
  rmdirSync(enlace); // se quita el enlace antes de borrar la carpeta de prueba
});

test('un archivo nuevo en una carpeta real del proyecto sí cuenta como dentro', () => {
  const { proyecto, enlace } = conEnlace();
  mkdirSync(join(proyecto, 'sub'));
  assert.equal(dentroDeReal(join(proyecto, 'sub', 'nuevo', 'todavia-no-existe.txt'), proyecto), true);
  rmdirSync(enlace);
});

test('rutaReal sube hasta lo que existe y añade lo que falta', () => {
  const { proyecto, enlace } = conEnlace();
  assert.equal(rutaReal(join(proyecto, 'a', 'b.txt')).endsWith(join('proyecto', 'a', 'b.txt')), true);
  rmdirSync(enlace);
});

test('un enlace colgante (su destino ya no existe) no se trata como archivo nuevo: se deniega', () => {
  const { proyecto, fuera, enlace } = conEnlace();
  rmdirSync(fuera); // el enlace sigue ahí pero ya no apunta a nada
  assert.throws(() => rutaReal(join(enlace, 'x.txt')));
  assert.throws(() => dentroDeReal(join(enlace, 'x.txt'), proyecto));
  rmdirSync(enlace);
});

test('por defecto, en Windows se ignoran las mayúsculas y en otros sistemas no', () => {
  const windows = process.platform === 'win32';
  assert.equal(normalizarRuta('/Abc/Def') === normalizarRuta('/abc/def'), windows);
  assert.equal(dentroDe('/Abc/Def', '/abc'), windows);
});

test('con el parámetro explícito manda el parámetro', () => {
  assert.equal(normalizarRuta('/Abc', true).endsWith('/abc'), true);
  assert.equal(normalizarRuta('/Abc', false).endsWith('/Abc'), true);
  assert.equal(dentroDe('/Abc/x', '/abc', true), true);
  assert.equal(dentroDe('/Abc/x', '/abc', false), false);
});

test('una ruta con un carácter NUL lanza en vez de darse por buena', () => {
  assert.throws(() => rutaReal('uno\0dos'));
  assert.throws(() => dentroDeReal('uno\0dos', BASE));
});

test('una ruta en una unidad que no existe lanza en vez de repetirse sin fin', { skip: process.platform !== 'win32' }, () => {
  const libre = 'ZYXWVUTSRQPONMLKJIHGFED'.split('').find((l) => !existsSync(`${l}:/`));
  assert.throws(() => rutaReal(`${libre}:/nada/aqui`), { code: 'ENOENT' });
});
