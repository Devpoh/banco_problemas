@echo off
chcp 65001 >nul
title Banco de problemas
cd /d "%~dp0"

echo.
echo  ============================================
echo   Banco de problemas - preparando todo
echo  ============================================
echo.

rem ---------- 1. Python 3.13 ----------
set "PY="
py -3.13 --version >nul 2>&1 && set "PY=py -3.13"
if not defined PY (
  python --version 2>nul | findstr /b /c:"Python 3.13" >nul && set "PY=python"
)
if not defined PY (
  echo  [Falta Python 3.13]
  echo.
  echo  Este programa necesita exactamente la versión 3.13 de Python.
  echo  Descárgala en https://www.python.org/downloads/ y, al instalar,
  echo  marca la casilla "Add python.exe to PATH". Después vuelve a abrir INICIAR.bat.
  echo.
  pause
  exit /b 1
)

rem ---------- 2. Node.js ----------
node --version >nul 2>&1
if errorlevel 1 (
  echo  [Falta Node.js]
  echo.
  echo  Descárgalo en https://nodejs.org/ ^(versión LTS^), instálalo con las opciones
  echo  por defecto y vuelve a abrir INICIAR.bat.
  echo.
  pause
  exit /b 1
)

rem ---------- 3. PostgreSQL 17 ----------
set "PGB="
if defined PG_BIN if exist "%PG_BIN%\pg_ctl.exe" set "PGB=%PG_BIN%"
if not defined PGB if exist "%ProgramFiles%\PostgreSQL\17\bin\pg_ctl.exe" set "PGB=%ProgramFiles%\PostgreSQL\17\bin"
if not defined PGB if exist "%ProgramFiles%\PostgreSQL\18\bin\pg_ctl.exe" set "PGB=%ProgramFiles%\PostgreSQL\18\bin"
if not defined PGB (
  echo  [Falta PostgreSQL 17]
  echo.
  echo  Descárgalo en https://www.postgresql.org/download/windows/ e instálalo con las
  echo  opciones por defecto. Te pedirá una contraseña: pon la que quieras, este programa
  echo  no la usa. Después vuelve a abrir INICIAR.bat.
  echo.
  pause
  exit /b 1
)
if not exist "%PGB%\..\share\extension\unaccent.control" (
  echo  [A tu PostgreSQL le falta la extensión unaccent]
  echo.
  echo  El instalador oficial de PostgreSQL para Windows la incluye. Instala ese
  echo  y vuelve a abrir INICIAR.bat.
  echo.
  pause
  exit /b 1
)
set "PG_BIN=%PGB%"

rem ---------- 4. Entorno de Python con las librerías incluidas ----------
if not exist ".venv\Scripts\python.exe" (
  echo  Preparando el entorno de Python. Solo se hace la primera vez.
  %PY% -m venv .venv
  if errorlevel 1 (
    echo  No pude crear el entorno de Python. Revisa que Python 3.13 esté bien instalado.
    pause
    exit /b 1
  )
  robocopy "librerias" ".venv\Lib\site-packages" /E /NFL /NDL /NJH /NJS /NP >nul
  if errorlevel 8 (
    echo  No pude copiar las librerías de la carpeta "librerias".
    pause
    exit /b 1
  )
)
".venv\Scripts\python.exe" manage.py check >nul 2>&1
if errorlevel 1 (
  echo  El entorno de Python no arranca. Cierra esta ventana, borra la carpeta ".venv"
  echo  y vuelve a abrir INICIAR.bat.
  pause
  exit /b 1
)

rem ---------- 5. Arrancar ----------
echo  Todo listo. Arrancando el portal...
echo  La primera vez tarda un minuto: crea la base de datos y carga los datos de ejemplo.
echo  El navegador se abrirá solo. Para apagarlo, cierra esta ventana o pulsa Ctrl+C.
echo.

rem Cuando el servidor responde: carga los datos de ejemplo una sola vez y abre el navegador.
start "" /b powershell -NoProfile -WindowStyle Hidden -Command "$u='http://127.0.0.1:8000/'; for($i=0;$i -lt 180;$i++){ try { Invoke-WebRequest $u -UseBasicParsing -TimeoutSec 2 | Out-Null; break } catch { Start-Sleep -Seconds 1 } }; if (-not (Test-Path 'datos\demo-cargada.txt')) { & '.venv\Scripts\python.exe' manage.py loaddata datos_demo\demo.json; if ($LASTEXITCODE -eq 0) { Set-Content 'datos\demo-cargada.txt' 'ok' } }; Start-Process $u"

node scripts\dev.mjs

echo.
echo  Servidor apagado.
pause
