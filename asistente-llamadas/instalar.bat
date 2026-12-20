@echo off
cd /d "%~dp0"
echo Instalando el Asistente de llamadas...
where python >nul 2>nul
if errorlevel 1 (
  echo.
  echo No encuentro Python. Instala Python 3.12 desde python.org
  echo y marca la casilla "Add Python to PATH". Luego vuelve a abrir este archivo.
  pause
  exit /b 1
)
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo Algo fallo en la instalacion. Copia el error de arriba y mandamelo.
  pause
  exit /b 1
)
echo.
echo Listo. Ahora abre crear_accesos.bat para poner el icono en tu escritorio,
echo o abre iniciar.bat para probarla.
pause
