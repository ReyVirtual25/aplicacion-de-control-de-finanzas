@echo off
setlocal
cd /d "%~dp0"
title Actualizando el Asistente de llamadas
echo ==========================================================
echo    Actualizando el Asistente de llamadas
echo    Tu config.json y tu conocimiento.json NO se tocan.
echo ==========================================================
if not exist .venv\Scripts\python.exe goto noinstall
echo.
echo Cerrando la app si esta abierta...
taskkill /f /im pythonw.exe >nul 2>nul
echo Bajando la version nueva...
set "TMPD=%TEMP%\asistente-update"
if exist "%TMPD%" rmdir /s /q "%TMPD%"
mkdir "%TMPD%"
powershell -NoProfile -Command "$ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/ReyVirtual25/aplicacion-de-control-de-finanzas/archive/refs/heads/claude/wizardly-darwin-ee3fle.zip' -OutFile ($env:TMPD + '\update.zip'); Expand-Archive -Force ($env:TMPD + '\update.zip') $env:TMPD"
if errorlevel 1 goto nodownload
set "SRC="
for /d %%D in ("%TMPD%\*") do if exist "%%D\asistente-llamadas\app" set "SRC=%%D\asistente-llamadas"
if not defined SRC goto nodownload
echo Copiando archivos nuevos...
rem Base de conocimiento: se actualiza solo si no la has editado
if not exist app\conocimiento_original.json (
  copy /y conocimiento.json conocimiento.respaldo.json >nul
  copy /y "%SRC%\conocimiento.json" conocimiento.json >nul
  echo   Base de conocimiento actualizada. Tu version anterior quedo en conocimiento.respaldo.json
  goto kbdone
)
fc /b conocimiento.json app\conocimiento_original.json >nul 2>nul
if errorlevel 1 (
  echo   Tu base de conocimiento tiene cambios tuyos: no la toco.
  copy /y "%SRC%\conocimiento.json" conocimiento.nuevo.json >nul
  echo   La version nueva quedo en conocimiento.nuevo.json por si quieres verla.
) else (
  copy /y "%SRC%\conocimiento.json" conocimiento.json >nul
  echo   Base de conocimiento actualizada.
)
:kbdone
robocopy "%SRC%\app" "%CD%\app" /E /NFL /NDL /NJH /NJS /NP >nul
for %%F in (README.md requirements.txt instalar.bat iniciar.bat crear_accesos.bat ver_dispositivos.bat) do copy /y "%SRC%\%%F" "%CD%\%%F" >nul
copy /y "%SRC%\actualizar.bat" "%CD%\actualizar.nuevo" >nul
echo Revisando librerias...
.venv\Scripts\python.exe -m pip install -r requirements.txt --quiet --disable-pip-version-check
rmdir /s /q "%TMPD%"
echo.
echo ==========================================================
echo    LISTO. La abro con la version nueva.
echo ==========================================================
start "" ".venv\Scripts\pythonw.exe" -m app.main
timeout /t 3 /nobreak >nul
if exist actualizar.nuevo move /y actualizar.nuevo actualizar.bat >nul & exit /b 0
exit /b 0
:noinstall
echo Primero abre instalar.bat
pause
exit /b 1
:nodownload
echo.
echo No pude bajar la version nueva. Revisa tu internet y vuelve a intentar.
pause
exit /b 1
