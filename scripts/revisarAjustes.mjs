// Reglas de seguridad de los permisos de .claude/settings.json, convertidas en código para que
// un cambio de permisos no pueda aflojarlas sin que un test se ponga rojo (lección de las
// revisiones de seguridad del 18/11/2026).

// Lo único que se permite ejecutar con intérprete: scripts del repo, pruebas y las herramientas del venv.
const INTERPRETES_PERMITIDOS = [
  /^(Bash|PowerShell)\(node scripts\/\*\)$/,
  /^(Bash|PowerShell)\(node --test (scripts|pruebas)\/\*\)$/,
  /^(Bash|PowerShell)\(python scripts\/\*\)$/,
  /^Bash\(\.venv\/Scripts\/python -m (pytest|ruff|mypy)\*\)$/,
  /^PowerShell\(\.venv\\\\Scripts\\\\python -m (pytest|ruff|mypy)\*\)$/,
  // manage.py solo para mantenimiento: `shell` ejecutaría código arbitrario.
  /^Bash\(\.venv\/Scripts\/python manage\.py (check|makemigrations|migrate|showmigrations|collectstatic|runserver)\*\)$/,
  /^PowerShell\(\.venv\\\\Scripts\\\\python manage\.py (check|makemigrations|migrate|showmigrations|collectstatic|runserver)\*\)$/,
];

const EMPIEZA_CON_INTERPRETE = /^(Bash|PowerShell)\((node|python|\.venv)/;

/** Devuelve la lista de problemas de un objeto de ajustes (vacía si todo está en orden). */
export function revisarAjustes(ajustes) {
  const problemas = [];
  const permitir = ajustes?.permissions?.allow ?? [];
  const denegar = ajustes?.permissions?.deny ?? [];

  for (const regla of [...permitir, ...denegar]) {
    if (typeof regla !== 'string') problemas.push(`regla que no es texto: ${JSON.stringify(regla)}`);
  }

  for (const regla of permitir.filter((r) => typeof r === 'string')) {
    if (EMPIEZA_CON_INTERPRETE.test(regla) && !INTERPRETES_PERMITIDOS.some((p) => p.test(regla))) {
      problemas.push(`comodín de intérprete permitido: ${regla}`);
    }
    if (/^(Bash|PowerShell)\(git (branch|checkout|switch)\b.*\*/.test(regla) && /git branch/.test(regla)) {
      problemas.push(`git branch no admite comodines al permitir: ${regla}`);
    }
  }

  // Todo lo que se deniega en Bash se deniega igual en PowerShell (git, python -c, node -e).
  const duplicables = denegar.filter((r) => typeof r === 'string' && /^Bash\((git |\*python\*|node )/.test(r));
  for (const regla of duplicables) {
    const gemela = regla.replace(/^Bash\(/, 'PowerShell(');
    if (!denegar.includes(gemela)) problemas.push(`falta la denegación gemela en PowerShell: ${gemela}`);
  }

  // git abrevia las opciones largas (--disc = --discard-changes): se deniegan todas, no una a una.
  for (const regla of ['Bash(git switch* --*)', 'Bash(git checkout* --*)']) {
    if (!denegar.includes(regla)) problemas.push(`falta denegar toda opción larga: ${regla}`);
  }
  if (!denegar.some((r) => /python\*? -c/.test(r))) problemas.push('no se deniega python -c');
  if (!denegar.some((r) => /^Bash\(node -e/.test(r))) problemas.push('no se deniega node -e');
  return problemas;
}
