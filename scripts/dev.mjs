#!/usr/bin/env node
// `npm run dev`: PostgreSQL del equipo con datos propios en D: + migraciones + Django, sin Docker.
// Ctrl+C apaga ambos. No toca el servicio de PostgreSQL ya instalado (puerto 5432).
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const RAIZ = dirname(dirname(fileURLToPath(import.meta.url)));
const CARPETA_PG = join(RAIZ, 'datos', 'postgres');
const BIN = process.env.PG_BIN || 'C:\\Program Files\\PostgreSQL\\17\\bin';
const DATOS = join(CARPETA_PG, 'data');
const REGISTRO = join(CARPETA_PG, 'postgres.log');
const PYTHON = join(RAIZ, '.venv', 'Scripts', 'python.exe');

// Solo local: deben coincidir con los valores por defecto de config/settings.py.
const HOST = '127.0.0.1';
const PUERTO = '54318';
const USUARIO = 'banco';
const BASE = 'banco';
const CLAVE_LOCAL = 'banco_local';
const DIRECCION_DJANGO = '127.0.0.1:8000';

const entorno = { ...process.env, PGPASSWORD: CLAVE_LOCAL };
const pg = (programa) => join(BIN, `${programa}.exe`);
const conexion = ['-h', HOST, '-p', PUERTO, '-U', USUARIO];

function ejecutar(programa, argumentos, opciones = {}) {
  const r = spawnSync(programa, argumentos, { cwd: RAIZ, env: entorno, stdio: 'inherit', ...opciones });
  if (r.error) throw r.error;
  return r;
}

function exigir(programa, argumentos, opciones) {
  const r = ejecutar(programa, argumentos, opciones);
  if (r.status !== 0) throw new Error(`Falló ${programa} (código ${r.status}).`);
  return r;
}

function inicializar() {
  if (existsSync(join(DATOS, 'PG_VERSION'))) return;
  const archivoClave = join(RAIZ, '.temporal', 'pg-clave-inicial');
  mkdirSync(dirname(archivoClave), { recursive: true });
  writeFileSync(archivoClave, CLAVE_LOCAL);
  try {
    exigir(pg('initdb'), ['-D', DATOS, '-U', USUARIO, '-A', 'scram-sha-256', `--pwfile=${archivoClave}`,
      '-E', 'UTF8', '--locale-provider=builtin', '--locale=C', '--builtin-locale=C.UTF-8']);
  } finally {
    rmSync(archivoClave, { force: true });
  }
}

const postgresActivo = () =>
  ejecutar(pg('pg_ctl'), ['status', '-D', DATOS], { stdio: 'ignore' }).status === 0;

function arrancarPostgres() {
  // stdio ignorado: si heredara la consola, pg_ctl dejaría este proceso esperando.
  exigir(pg('pg_ctl'), ['start', '-w', '-D', DATOS, '-l', REGISTRO, '-o', `-h ${HOST} -p ${PUERTO}`],
    { stdio: 'ignore' });
}

function crearBaseSiFalta() {
  const r = exigir(pg('psql'), [...conexion, '-d', 'postgres', '-tAc',
    `SELECT 1 FROM pg_database WHERE datname = '${BASE}'`], { stdio: ['ignore', 'pipe', 'inherit'], encoding: 'utf8' });
  if (r.stdout.trim() !== '1') exigir(pg('createdb'), [...conexion, BASE]);
}

function main() {
  if (!existsSync(pg('pg_ctl'))) {
    console.error(`No encuentro PostgreSQL en ${BIN}. Indica su carpeta bin con la variable PG_BIN.`);
    return 1;
  }
  // Sin este manejador, Ctrl+C mataría a Node antes de apagar PostgreSQL.
  process.on('SIGINT', () => {});
  inicializar();
  const loArrancamos = !postgresActivo();
  if (loArrancamos) arrancarPostgres();
  try {
    crearBaseSiFalta();
    exigir(PYTHON, ['manage.py', 'migrate', '--noinput']);
    console.log(`\nPortal en http://${DIRECCION_DJANGO}/ (Ctrl+C para parar)\n`);
    ejecutar(PYTHON, ['manage.py', 'runserver', DIRECCION_DJANGO]);
    return 0;
  } finally {
    if (loArrancamos) ejecutar(pg('pg_ctl'), ['stop', '-w', '-m', 'fast', '-D', DATOS], { stdio: 'ignore' });
  }
}

try {
  process.exitCode = main();
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
