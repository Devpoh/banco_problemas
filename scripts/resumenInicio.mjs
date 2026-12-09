// Arma el resumen de ~6 líneas que el hook SessionStart le da a Claude al empezar (también tras
// /clear y al compactar), para que no gaste turnos averiguando dónde estaba el trabajo.
import { existsSync, readFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { join } from 'node:path';

const CLAVES = ['modo', 'fase', 'modelo', 'siguiente'];

/** Lee las líneas `clave: valor` de docs/mapa/estado.md (solo las claves conocidas, la primera de cada una). */
export function leerEstado(texto) {
  const datos = {};
  for (const linea of texto.split('\n')) {
    const m = /^(\w+):\s*(.+?)\s*$/.exec(linea);
    if (m && CLAVES.includes(m[1]) && !(m[1] in datos)) datos[m[1]] = m[2];
  }
  return datos;
}

/** Texto final a partir de datos ya recogidos; lo que falte se omite. */
export function resumen({ estado = {}, rama, commit, sinCommit, verificar }) {
  const lineas = ['Banco de problemas — resumen de inicio'];
  if (estado.modo || estado.fase) lineas.push(`Modo: ${estado.modo ?? '?'} · Fase: ${estado.fase ?? '?'}`);
  if (estado.modelo) lineas.push(`Modelo y esfuerzo recomendados: ${estado.modelo}`);
  if (estado.siguiente) lineas.push(`Siguiente: ${estado.siguiente}`);
  if (rama) lineas.push(`Git: rama ${rama} · último commit ${commit ?? '?'} · ${sinCommit ?? 0} archivo(s) sin commit`);
  if (verificar) lineas.push(`Último verificar: ${verificar.resultado} (${verificar.fecha})`);
  lineas.push('Lee docs/mapa/estado.md y el archivo de tu fase en .claude/plans/ antes de empezar.');
  return lineas.join('\n');
}

function git(raiz, args) {
  const r = spawnSync('git', args, { cwd: raiz, encoding: 'utf8', timeout: 3000 }); // sabotaje-ignorar: equivalente, solo un tope de espera
  return r.status === 0 ? r.stdout.trim() : undefined;
}

function leerJson(ruta) {
  try {
    return existsSync(ruta) ? JSON.parse(readFileSync(ruta, 'utf8')) : undefined;
  } catch {
    return undefined;
  }
}

/** Recoge los datos del proyecto en `raiz`. Nunca lanza: lo que no se pueda leer se omite. */
export function recoger(raiz) {
  let estado = {};
  try {
    const ruta = join(raiz, 'docs', 'mapa', 'estado.md');
    if (existsSync(ruta)) estado = leerEstado(readFileSync(ruta, 'utf8'));
  } catch {
    // sin estado: se resume lo demás
  }
  const porcelana = git(raiz, ['status', '--porcelain']);
  return {
    estado,
    rama: git(raiz, ['branch', '--show-current']),
    commit: git(raiz, ['log', '-1', '--format=%h %s']),
    sinCommit: porcelana === undefined ? undefined : porcelana.split('\n').filter(Boolean).length,
    verificar: leerJson(join(raiz, '.temporal', 'metricas', 'verificar.json')),
  };
}
