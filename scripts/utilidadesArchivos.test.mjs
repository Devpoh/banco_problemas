import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  LIMITE_AVISO, LIMITE_LINEAS, contarLineasTexto, esTexto, exentoDeLimite, nivelDeLineas, normalizar,
} from './utilidadesArchivos.mjs';

test('cuenta líneas con y sin salto final, y un texto vacío es cero', () => {
  assert.equal(contarLineasTexto(''), 0);
  assert.equal(contarLineasTexto('a'), 1);
  assert.equal(contarLineasTexto('a\n'), 1);
  assert.equal(contarLineasTexto('a\nb'), 2);
  assert.equal(contarLineasTexto('a\nb\n'), 2);
});

test('el nivel cambia justo al pasar cada límite, no al alcanzarlo', () => {
  assert.equal(LIMITE_AVISO, 500);
  assert.equal(LIMITE_LINEAS, 600);
  assert.equal(nivelDeLineas(500), 'ok');
  assert.equal(nivelDeLineas(501), 'aviso');
  assert.equal(nivelDeLineas(600), 'aviso');
  assert.equal(nivelDeLineas(601), 'bloqueo');
});

test('reconoce archivos de texto de Python y JavaScript y descarta binarios', () => {
  assert.equal(esTexto('banco/problemas/flujo.py'), true);
  assert.equal(esTexto('static/js/catalogo.JS'), true);
  assert.equal(esTexto('scripts/guardian.mjs'), true);
  assert.equal(esTexto('media/adjunto.pdf'), false);
  assert.equal(esTexto('static/fuentes/texto.woff2'), false);
});

test('el lockfile, las migraciones y las librerías de terceros quedan fuera del límite; el código no', () => {
  assert.equal(exentoDeLimite('package-lock.json'), true);
  assert.equal(exentoDeLimite('banco/problemas/migrations/0001_initial.py'), true);
  assert.equal(exentoDeLimite('static\\vendor\\htmx.min.js'), true);
  assert.equal(exentoDeLimite('pruebas/test_flujo.py'), false);
  assert.equal(exentoDeLimite('banco/problemas/flujo.py'), false);
  assert.equal(exentoDeLimite('banco/problemas/migrations/notas.py'), false);
});

test('normaliza las barras de Windows', () => {
  assert.equal(normalizar('a\\b\\c.py'), 'a/b/c.py');
});
