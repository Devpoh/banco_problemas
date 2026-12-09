// Decide si una ruta queda dentro de una carpeta. Lo usa el hook soloEnProyecto.
import { lstatSync, realpathSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';

/** Normaliza para comparar: barras normales, sin barra final y, en Windows, sin mayúsculas. */
export function normalizarRuta(ruta, windows = process.platform === 'win32') {
  let r = resolve(ruta).replaceAll('\\', '/').replace(/\/+$/, '');
  if (windows) r = r.toLowerCase();
  return r;
}

/** true si `ruta` es `carpeta` o está debajo de ella (no vale un prefijo: "banco-otro"). Solo texto. */
export function dentroDe(ruta, carpeta, windows = process.platform === 'win32') {
  const r = normalizarRuta(ruta, windows);
  const c = normalizarRuta(carpeta, windows);
  return r === c || r.startsWith(`${c}/`);
}

function existeSinSeguirEnlaces(ruta) {
  try {
    lstatSync(ruta);
    return true;
  } catch (error) {
    if (error.code === 'ENOENT') return false;
    return true; // sabotaje-ignorar: equivalente, no hay forma portable de provocar un error distinto de ENOENT; no se puede saber: se trata como existente, o sea, se deniega
  }
}

/**
 * Ruta real: resuelve enlaces simbólicos y junctions. Si el destino aún no existe, resuelve la
 * carpeta existente más cercana y le añade lo que falta. Otro error que no sea "no existe" se lanza.
 */
export function rutaReal(ruta) {
  let actual = resolve(ruta);
  const resto = [];
  for (;;) {
    try {
      return join(realpathSync.native(actual), ...resto.reverse());
    } catch (error) {
      const padre = dirname(actual);
      if (error.code !== 'ENOENT' || padre === actual) throw error;
      // Un enlace colgante "no existe" para realpath pero sí para lstat: escribir a través de él
      // crearía el archivo fuera de la carpeta. Solo es "falta" lo que lstat también da por inexistente.
      if (existeSinSeguirEnlaces(actual)) throw error;
      resto.push(basename(actual));
      actual = padre;
    }
  }
}

/** Como `dentroDe`, pero mirando adónde apuntan de verdad los enlaces: un enlace no es una puerta de salida. */
export function dentroDeReal(ruta, carpeta, windows = process.platform === 'win32') { // sabotaje-ignorar: equivalente, la ruta real ya trae las mayúsculas del disco
  return dentroDe(rutaReal(ruta), rutaReal(carpeta), windows);
}
