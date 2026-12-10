#!/usr/bin/env node
// Lo lanza INICIAR.bat: espera al portal, carga los datos de ejemplo una sola vez y abre el navegador.
// Va en un script y no en un `powershell -Command` dentro del .bat: ese comando fallaba sin avisar.
import { spawnSync } from 'node:child_process';
import { existsSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { setTimeout as esperar } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';

const RAIZ = dirname(dirname(fileURLToPath(import.meta.url)));
const PORTAL = 'http://127.0.0.1:8000/';
const MARCA = join(RAIZ, 'datos', 'demo-cargada.txt');
const PYTHON = join(RAIZ, '.venv', 'Scripts', 'python.exe');
const INTENTOS = 180;
const ESPERA_MS = 1000;
const PLAZO_RESPUESTA_MS = 2000;

async function portalResponde() {
  for (let intento = 0; intento < INTENTOS; intento += 1) {
    try {
      await fetch(PORTAL, { signal: AbortSignal.timeout(PLAZO_RESPUESTA_MS) });
      return true;
    } catch {
      await esperar(ESPERA_MS);
    }
  }
  return false;
}

if (!(await portalResponde())) {
  console.error('El portal no respondió: no se cargaron los datos de ejemplo.');
  process.exit(1);
}
if (!existsSync(MARCA)) {
  const carga = spawnSync(PYTHON, ['manage.py', 'loaddata', 'datos_demo/demo.json'], { cwd: RAIZ, stdio: 'inherit' });
  if (carga.status === 0) writeFileSync(MARCA, 'ok\n');
  else console.error('No pude cargar los datos de ejemplo; el error está arriba.');
}
spawnSync('cmd', ['/c', 'start', '', PORTAL]);
