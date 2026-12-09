import assert from 'node:assert/strict';
import { test } from 'node:test';
import { cola, planRapido, pythonDelVenv } from './verificar.mjs';

test('planRapido: una pieza de banco/ y su carpeta de pruebas dan la misma pieza', () => {
  const plan = planRapido(['banco/problemas/flujo.py', 'pruebas/problemas/test_flujo.py', 'pruebas/cuentas/test_x.py']);
  assert.deepEqual(plan.piezas, ['cuentas', 'problemas']);
  assert.equal(plan.completo, false);
  assert.equal(plan.python, true);
});

test('planRapido: lo compartido pide la verificación completa', () => {
  for (const ruta of ['config/settings.py', 'banco/problemas/models.py', 'pruebas/conftest.py', 'pyproject.toml', 'requirements-dev.txt', 'scripts/verificar.mjs']) {
    assert.equal(planRapido([ruta]).completo, true, ruta);
  }
  assert.equal(planRapido(['banco/cuentas/vistas.py']).completo, false);
});

test('planRapido: un script de Python de scripts/ pide las pruebas de pruebas/scripts', () => {
  assert.deepEqual(planRapido(['scripts/sabotaje.py']).piezas, ['scripts']);
  assert.deepEqual(planRapido(['scripts/guardian.mjs']).piezas, []);
});

test('planRapido: scripts y .claude activan sus tests; nada tocado no activa nada', () => {
  assert.equal(planRapido(['scripts/guardian.mjs']).scripts, true);
  assert.equal(planRapido(['.claude/hooks/alEmpezar.mjs']).scripts, true);
  const nada = planRapido([]);
  assert.deepEqual([nada.scripts, nada.python, nada.completo, nada.piezas], [false, false, false, []]);
});

test('cola deja las últimas n líneas no vacías', () => {
  assert.equal(cola('a\n\nb\nc\n', 2), 'b\nc');
  assert.equal(cola('', 5), '');
});

test('pythonDelVenv prefiere Scripts/python.exe y cae a bin/python', () => {
  assert.match(pythonDelVenv('/no/existe'), /bin[\\/]python$/);
});
