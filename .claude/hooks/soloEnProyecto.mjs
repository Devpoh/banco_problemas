// Hook PreToolUse (Write|Edit|NotebookEdit): en C: no hay espacio, así que todo va en D:.
// Solo se escribe dentro de la carpeta del proyecto (temporales en .temporal/) o en ~/.claude/
// (ajustes globales y planes de Claude Code). Cualquier otra ruta se deniega con el motivo.
import { readFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { isAbsolute, join, resolve } from 'node:path';
import { dentroDeReal } from '../../scripts/rutasPermitidas.mjs';

let entrada;
try {
  entrada = JSON.parse(readFileSync(0, 'utf8') || '{}');
} catch {
  process.exit(0);
}

const ruta = entrada.tool_input?.file_path ?? entrada.tool_input?.notebook_path;
if (!ruta) process.exit(0);

const proyecto = process.env.CLAUDE_PROJECT_DIR || entrada.cwd || process.cwd();
const absoluta = isAbsolute(ruta) ? ruta : resolve(entrada.cwd || proyecto, ruta);

// Se mira la ruta real (enlaces y junctions resueltos). Si no se puede resolver, se deniega.
let permitida;
try {
  permitida = dentroDeReal(absoluta, proyecto) || dentroDeReal(absoluta, join(homedir(), '.claude'));
} catch {
  // sin poder resolverla, `permitida` queda sin definir y se deniega
}
if (permitida) process.exit(0);

process.stdout.write(
  JSON.stringify({
    hookSpecificOutput: {
      hookEventName: 'PreToolUse',
      permissionDecision: 'deny',
      permissionDecisionReason:
        `No se escribe fuera del proyecto (${absoluta}). Los temporales van a .temporal/ dentro de la carpeta del proyecto.`,
    },
  }),
);
