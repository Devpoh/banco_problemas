// Los permisos del proyecto cumplen las reglas de seguridad, y los JSON de .claude/ son válidos.
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { revisarAjustes } from './revisarAjustes.mjs';

const RAIZ = join(dirname(fileURLToPath(import.meta.url)), '..');
const leer = (ruta) => JSON.parse(readFileSync(join(RAIZ, ruta), 'utf8'));

test('settings.json es JSON válido y cumple las reglas de seguridad', () => {
  assert.deepEqual(revisarAjustes(leer('.claude/settings.json')), []);
});

test('settings.local.json, si existe, es JSON válido', (t) => {
  if (!existsSync(join(RAIZ, '.claude/settings.local.json'))) return t.skip('no existe en esta máquina');
  assert.equal(typeof leer('.claude/settings.local.json'), 'object');
});

const bueno = () => ({
  permissions: {
    allow: ['Bash(node scripts/*)', 'Bash(git branch --list)'],
    deny: [
      'Bash(git reset --hard*)', 'PowerShell(git reset --hard*)',
      'Bash(git switch* --*)', 'PowerShell(git switch* --*)',
      'Bash(git checkout* --*)', 'PowerShell(git checkout* --*)',
      'Bash(*python* -c *)', 'PowerShell(*python* -c *)', 'Bash(node -e*)', 'PowerShell(node -e*)',
    ],
  },
});

test('un ajuste sano no da problemas (control del test)', () => {
  assert.deepEqual(revisarAjustes(bueno()), []);
});

test('un comodín de intérprete permitido se señala', () => {
  const a = bueno();
  a.permissions.allow.push('Bash(python *)');
  assert.deepEqual(revisarAjustes(a), ['comodín de intérprete permitido: Bash(python *)']);
});

test('el comodín del python del venv también se señala, solo valen -m pytest, ruff y mypy', () => {
  const a = bueno();
  a.permissions.allow.push('Bash(.venv/Scripts/python *)', 'Bash(.venv/Scripts/python -m pytest*)');
  assert.deepEqual(revisarAjustes(a), ['comodín de intérprete permitido: Bash(.venv/Scripts/python *)']);
});

test('manage.py solo admite mantenimiento: shell se señala', () => {
  const a = bueno();
  a.permissions.allow.push('Bash(.venv/Scripts/python manage.py migrate*)', 'Bash(.venv/Scripts/python manage.py shell*)');
  assert.deepEqual(revisarAjustes(a), ['comodín de intérprete permitido: Bash(.venv/Scripts/python manage.py shell*)']);
});

test('una denegación de git sin su gemela en PowerShell se señala', () => {
  const a = bueno();
  a.permissions.deny.push('Bash(git stash drop*)');
  assert.deepEqual(revisarAjustes(a), ['falta la denegación gemela en PowerShell: PowerShell(git stash drop*)']);
});

test('git branch con comodín entre lo permitido se señala', () => {
  const a = bueno();
  a.permissions.allow.push('Bash(git branch -vv*)');
  assert.deepEqual(revisarAjustes(a), ['git branch no admite comodines al permitir: Bash(git branch -vv*)']);
});

test('sin denegar el código en línea ni las opciones largas de switch y checkout se señala', () => {
  const a = bueno();
  a.permissions.deny = ['Bash(git reset --hard*)', 'PowerShell(git reset --hard*)'];
  assert.deepEqual(revisarAjustes(a), [
    'falta denegar toda opción larga: Bash(git switch* --*)',
    'falta denegar toda opción larga: Bash(git checkout* --*)',
    'no se deniega python -c',
    'no se deniega node -e',
  ]);
});

test('una regla que no es texto se señala', () => {
  const a = bueno();
  a.permissions.allow.push(42);
  assert.deepEqual(revisarAjustes(a), ['regla que no es texto: 42']);
});
