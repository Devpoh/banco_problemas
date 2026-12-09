@echo off
title Banco de problemas
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo No encuentro el entorno de Python en .venv
  pause
  exit /b 1
)

echo Arrancando Banco de problemas...
echo Para apagarlo, pulsa Ctrl+C en esta ventana.
echo.

rem Abre el navegador cuando Django ya responde; se rinde tras 2 minutos.
start "" /b powershell -NoProfile -WindowStyle Hidden -Command "$u='http://127.0.0.1:8000/'; for($i=0;$i -lt 120;$i++){ try { Invoke-WebRequest $u -UseBasicParsing -TimeoutSec 2 | Out-Null; Start-Process $u; break } catch { Start-Sleep -Seconds 1 } }"

node scripts\dev.mjs

echo.
echo Servidor apagado.
pause
