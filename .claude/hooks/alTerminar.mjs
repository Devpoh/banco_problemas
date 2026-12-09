// Hook Stop: ejecuta el guardián al terminar cada respuesta.
// Si falla, impide terminar (código 2) para que Claude arregle el mapa.
// En el segundo intento (stop_hook_active) ya no bloquea, para no entrar en bucle: avisa al usuario.
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const guardian = join(dirname(fileURLToPath(import.meta.url)), '..', '..', 'scripts', 'guardian.mjs');

let entrada = {};
try {
  entrada = JSON.parse(readFileSync(0, 'utf8') || '{}');
} catch {
  // Sin entrada válida: se revisa igualmente.
}

const resultado = spawnSync(process.execPath, [guardian], { encoding: 'utf8' });
if (resultado.status === 0) process.exit(0);

const informe = (resultado.stderr || resultado.stdout || 'El guardián falló sin informe.').trim();

if (entrada.stop_hook_active) {
  process.stdout.write(JSON.stringify({ systemMessage: `Aviso: el mapa sigue con errores.\n${informe}` }));
  process.exit(0);
}

process.stderr.write(`Antes de terminar, corrige el mapa o los archivos:\n${informe}\n`);
process.exit(2);
