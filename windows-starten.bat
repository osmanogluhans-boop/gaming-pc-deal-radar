@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Bitte zuerst windows-einrichten.bat ausfuehren.
  pause
  exit /b 1
)
echo === Gaming-PC Deal Radar - Laptop-Browser ===
echo Das Browserfenster bleibt offen. Der Laptop darf nicht schlafen.
echo Zum Beenden dieses Fensters Strg+C druecken.
.venv\Scripts\python.exe local_browser.py
echo Der Monitor wurde beendet.
pause
