@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
set PYTHONUNBUFFERED=1

set VENV_PY=C:\Users\Elisvan\.gemini\antigravity\scratch\asistente-voz\.venv\Scripts\python.exe

echo ===================================================================
echo    DESCARGANDO MODELO LOCAL QWEN (Qwen/Qwen2.5-1.5B-Instruct)
echo ===================================================================
echo.
echo Esto puede tardar unos minutos la primera vez (~3 GB)...
echo.

"%VENV_PY%" -X utf8 -c "from transformers import AutoTokenizer, AutoModelForCausalLM; AutoTokenizer.from_pretrained('Qwen/Qwen2.5-1.5B-Instruct'); AutoModelForCausalLM.from_pretrained('Qwen/Qwen2.5-1.5B-Instruct'); print('Modelo descargado correctamente!')"

echo.
pause
