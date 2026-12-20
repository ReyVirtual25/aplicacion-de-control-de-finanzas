@echo off
setlocal
cd /d "%~dp0"
title Instalando el Asistente de llamadas
echo ==========================================================
echo    Instalando el Asistente de llamadas
echo    Tarda unos 15 a 30 minutos. NO cierres esta ventana.
echo    Si Windows te pide permiso, dale que Si.
echo ==========================================================

rem Windows no acepta rutas muy largas: si la carpeta esta muy adentro, la copio a una ruta corta
set "DEST=%USERPROFILE%\asistente-llamadas"
powershell -NoProfile -Command "if ((Get-Location).Path.Length -gt 60) { exit 1 } else { exit 0 }"
if not errorlevel 1 goto pathok
if /i "%CD%"=="%DEST%" goto pathok
echo.
echo La carpeta esta en una ruta muy larga para Windows.
echo La copio a %DEST% y sigo desde ahi...
robocopy "%CD%" "%DEST%" /E /XD .venv /NFL /NDL /NJH /NJS /NP >nul
start "" "%DEST%\instalar.bat"
exit /b 0
:pathok

echo.
echo [1/6] Revisando Python...
call :findpy
if defined PY goto havepy
where winget >nul 2>nul
if errorlevel 1 goto nowinget
echo       Instalando Python 3.12...
winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
call :findpy
if defined PY goto havepy
winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements
call :findpy
if not defined PY goto nopy
:havepy
echo       Python listo.

echo.
echo [2/6] Revisando Ollama...
call :findollama
if defined OLLAMA goto haveollama
where winget >nul 2>nul
if errorlevel 1 goto nowinget
echo       Instalando Ollama...
winget install -e --id Ollama.Ollama --silent --accept-package-agreements --accept-source-agreements
call :findollama
if not defined OLLAMA goto noollama
:haveollama
echo       Ollama listo.

echo.
echo [3/6] Bajando el modelo que arma las notas, unos 2 GB...
"%OLLAMA%" list >nul 2>nul
if errorlevel 1 call :startollama
"%OLLAMA%" pull qwen2.5:3b
if errorlevel 1 echo       No se pudo bajar ahorita. Vuelve a abrir este archivo mas tarde.

echo.
echo [4/6] Instalando la app...
if not exist .venv\Scripts\python.exe "%PY%" -m venv .venv
if not exist .venv\Scripts\python.exe goto novenv
.venv\Scripts\python.exe -m pip install -r requirements.txt --disable-pip-version-check
if errorlevel 1 goto nopip

.venv\Scripts\python.exe -m app.preparar

echo.
echo Creando el icono en tu escritorio...
call crear_accesos.bat /nopause

echo.
echo ==========================================================
echo    LISTO. Ya puedes usar el Asistente de llamadas.
echo    La abro ahorita. Despues usa el icono del escritorio.
echo ==========================================================
start "" ".venv\Scripts\pythonw.exe" -m app.main
pause
exit /b 0

:findpy
set "PY="
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not defined PY if exist "%ProgramFiles%\Python312\python.exe" set "PY=%ProgramFiles%\Python312\python.exe"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
if not defined PY if exist "%ProgramFiles%\Python311\python.exe" set "PY=%ProgramFiles%\Python311\python.exe"
exit /b 0

:findollama
set "OLLAMA="
if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" set "OLLAMA=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
if not defined OLLAMA if exist "%ProgramFiles%\Ollama\ollama.exe" set "OLLAMA=%ProgramFiles%\Ollama\ollama.exe"
exit /b 0

:startollama
if exist "%LOCALAPPDATA%\Programs\Ollama\ollama app.exe" start "" "%LOCALAPPDATA%\Programs\Ollama\ollama app.exe"
if not exist "%LOCALAPPDATA%\Programs\Ollama\ollama app.exe" start "" /min "%OLLAMA%" serve
timeout /t 10 /nobreak >nul
exit /b 0

:nowinget
echo.
echo No encuentro el instalador de Windows, winget.
echo Abre la Microsoft Store, busca "Instalador de aplicacion" o "App Installer",
echo actualizalo y vuelve a abrir este archivo.
pause
exit /b 1

:nopy
echo.
echo No pude instalar Python. Toma foto de esta ventana y mandamela.
pause
exit /b 1

:noollama
echo.
echo No pude instalar Ollama. Toma foto de esta ventana y mandamela.
pause
exit /b 1

:novenv
echo.
echo No pude preparar la carpeta de la app. Toma foto de esta ventana y mandamela.
pause
exit /b 1

:nopip
echo.
echo Algo fallo instalando la app. Toma foto de esta ventana y mandamela.
pause
exit /b 1
