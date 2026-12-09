// Hook PostToolUse (Write|Edit): a partir de 550 líneas avisa a Claude para dividir con calma;
// a partir de 600 lo frena (código 2) hasta que divida el archivo.
import { existsSync, readFileSync } from 'node:fs';
import {
  LIMITE_AVISO, LIMITE_LINEAS, contarLineas, esTexto, exentoDeLimite, nivelDeLineas,
} from '../../scripts/utilidadesArchivos.mjs';

let ruta;
try {
  ruta = JSON.parse(readFileSync(0, 'utf8') || '{}').tool_input?.file_path;
} catch {
  process.exit(0);
}

if (!ruta || !existsSync(ruta) || !esTexto(ruta) || exentoDeLimite(ruta)) process.exit(0);

const lineas = contarLineas(ruta);
const nivel = nivelDeLineas(lineas);

if (nivel === 'bloqueo') {
  process.stderr.write(
    `${ruta} tiene ${lineas} líneas (límite ${LIMITE_LINEAS}). Divídelo por tema y actualiza el mapa antes de seguir.\n`,
  );
  process.exit(2);
}

if (nivel === 'aviso') {
  process.stdout.write(
    JSON.stringify({
      hookSpecificOutput: {
        hookEventName: 'PostToolUse',
        additionalContext: `Aviso: ${ruta} tiene ${lineas} líneas (aviso a partir de ${LIMITE_AVISO}, bloqueo a partir de ${LIMITE_LINEAS}). Planea dividirlo por tema.`,
      },
    }),
  );
}
