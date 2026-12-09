// Hook SessionStart: le da a Claude un resumen corto del estado del trabajo (modo, fase, modelo
// recomendado, git, último verificar). Nunca falla: ante un error, una sola línea de aviso.
import { join } from 'node:path';
import { recoger, resumen } from '../../scripts/resumenInicio.mjs';

function salida(texto) {
  process.stdout.write(
    JSON.stringify({ hookSpecificOutput: { hookEventName: 'SessionStart', additionalContext: texto } }),
  );
}

try {
  const raiz = process.env.CLAUDE_PROJECT_DIR || join(import.meta.dirname, '..', '..');
  salida(resumen(recoger(raiz)));
} catch (error) {
  salida(`Banco de problemas: no se pudo armar el resumen de inicio (${error?.message ?? 'error'}). Lee docs/mapa/estado.md.`);
}
