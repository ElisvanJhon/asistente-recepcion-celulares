@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
set PYTHONUNBUFFERED=1

set VENV_PY=C:\Users\Elisvan\.gemini\antigravity\scratch\asistente-voz\.venv\Scripts\python.exe

if exist "%VENV_PY%" (
    echo ===================================================================
    echo    ASISTENTE DE CATALOGACION POR VOZ - INICIANDO
    echo ===================================================================
    echo.
    echo Abriendo la aplicacion en tu navegador...
    echo Presiona Ctrl+C en esta ventana cuando quieras detener el servidor.
    echo.
    "%VENV_PY%" -X utf8 app.py %*
) else (
    echo Error: No se encontro el entorno virtual en:
    echo %VENV_PY%
    pause
)
