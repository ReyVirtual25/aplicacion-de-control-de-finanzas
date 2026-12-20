@echo off
cd /d "%~dp0"
if not exist .venv (
  echo Primero abre instalar.bat
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
python -m app.main
if errorlevel 1 pause
