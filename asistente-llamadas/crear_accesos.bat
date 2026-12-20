@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\pythonw.exe (
  echo Primero abre instalar.bat
  pause
  exit /b 1
)
set "APPDIR=%~dp0"
powershell -NoProfile -Command "$w=New-Object -ComObject WScript.Shell; $s=$w.CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Asistente de llamadas.lnk'); $s.TargetPath=$env:APPDIR+'.venv\Scripts\pythonw.exe'; $s.Arguments='-m app.main'; $s.WorkingDirectory=$env:APPDIR; $s.Save()"
echo Listo: hay un acceso directo "Asistente de llamadas" en tu escritorio.
echo.
choice /M "Quieres que la app se abra sola (minimizada) cada vez que prendes la computadora"
if errorlevel 2 goto fin
powershell -NoProfile -Command "$w=New-Object -ComObject WScript.Shell; $s=$w.CreateShortcut([Environment]::GetFolderPath('Startup')+'\Asistente de llamadas.lnk'); $s.TargetPath=$env:APPDIR+'.venv\Scripts\pythonw.exe'; $s.Arguments='-m app.main --minimizada'; $s.WorkingDirectory=$env:APPDIR; $s.Save()"
echo Listo: se abrira sola al prender la computadora.
:fin
if /i "%~1"=="/nopause" exit /b 0
pause
