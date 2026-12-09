import assert from 'node:assert/strict';
import { test } from 'node:test';
import { TOPE_RESPALDOS, avisoRespaldos, lineasClave, leerResultado, nombreRespaldo, planPaso, sumarResultados } from './cerrar.mjs';

test('planPaso: formatea solo el Python propio y sabotea solo si cambió la lógica crítica o su test', () => {
  const plan = planPaso(['banco/problemas/flujo.py', 'pruebas/problemas/test_flujo.py', 'scripts/x.mjs', 'docs/mapa/a.md', 'otro/b.py']);
  assert.deepEqual(plan.formatear, ['banco/problemas/flujo.py', 'pruebas/problemas/test_flujo.py']);
  assert.equal(plan.sabotear, true);
  assert.equal(planPaso(['pruebas/problemas/test_permisos.py']).sabotear, true);
  assert.equal(planPaso(['banco/problemas/validadores.py']).sabotear, true);
  assert.equal(planPaso(['banco/problemas/servicios.py', 'scripts/sabotaje.py']).sabotear, false);
  assert.deepEqual(planPaso([]), { formatear: [], sabotear: false });
});

test('lineasClave deja los vivos (con tope) y las líneas de resultado, y calla el resto', () => {
  const salida = ['ruido', 'VIVO: a', 'VIVO: b', 'VIVO: c', 'más ruido', 'RESULTADO: 5 detectados, 3 vivos', 'ROJO pytest (1.0 s)'].join('\n');
  assert.deepEqual(lineasClave(salida, 2), ['VIVO: a', 'VIVO: b', '… y 1 vivo(s) más', 'RESULTADO: 5 detectados, 3 vivos', 'ROJO pytest (1.0 s)']);
  assert.deepEqual(lineasClave('solo ruido\n'), []);
});

test('leerResultado extrae detectados y vivos, y devuelve null si no hay línea', () => {
  assert.deepEqual(leerResultado('x\nRESULTADO: 12 detectados, 0 vivos (dirigido, 3 hilo(s), 40 s)'), { detectados: 12, vivos: 0 });
  assert.equal(leerResultado('ANDAMIO ROTO: algo'), null);
});

test('nombreRespaldo usa la fecha y limpia la rama de barras', () => {
  const nombre = nombreRespaldo(new Date('2026-11-18T03:07:45Z'), 'pulido/01');
  assert.equal(nombre, 'banco-2026-11-18-0307-pulido_01.bundle');
});

test('avisoRespaldos calla hasta el tope y avisa al pasarlo, recordando que borrar pide el sí del dueño', () => {
  assert.equal(TOPE_RESPALDOS, 5);
  assert.equal(avisoRespaldos(0), '');
  assert.equal(avisoRespaldos(TOPE_RESPALDOS), '');
  assert.match(avisoRespaldos(TOPE_RESPALDOS + 1), /hay más de 5: borrar los viejos pide tu «sí»/);
});

test('sumarResultados suma detectados y vivos, y una corrida que no terminó cuenta como 1 vivo', () => {
  assert.deepEqual(sumarResultados([{ detectados: 3, vivos: 0 }, { detectados: 5, vivos: 2 }]), { detectados: 8, vivos: 2 });
  assert.deepEqual(sumarResultados([{ detectados: 3, vivos: 0 }, null]), { detectados: 3, vivos: 1 });
  assert.deepEqual(sumarResultados([]), { detectados: 0, vivos: 0 });
});
