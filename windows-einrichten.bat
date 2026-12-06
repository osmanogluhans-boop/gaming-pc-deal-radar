@echo off
setlocal
cd /d "%~dp0"
echo === Gaming-PC Deal Radar - Windows 10 Einrichtung ===
where py >nul 2>nul
if %errorlevel% neq 0 (
  echo Python wurde nicht gefunden.
  echo Installiere Python von https://www.python.org/downloads/windows/
  echo Beim Installieren "Add Python to PATH" aktivieren.
  pause
  exit /b 1
)
py -3 -m venv .venv
if errorlevel 1 (
  echo Erstellung der Python-Umgebung fehlgeschlagen.
  pause
  exit /b 1
)
call .venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 goto failed
call .venv\Scripts\python.exe -m pip install -r requirements-local.txt
if errorlevel 1 goto failed
call .venv\Scripts\python.exe -m playwright install chromium
if errorlevel 1 goto failed
echo.
echo Einrichtung erfolgreich. Jetzt windows-starten.bat doppelklicken.
pause
exit /b 0
:failed
echo Fehler bei der Installation. Das Fenster fuer Details offen lassen.
pause
exit /b 1
