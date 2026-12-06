@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Bitte zuerst windows-einrichten.bat ausfuehren.
  pause
  exit /b 1
)
echo ==========================================
echo EINMALIG: Shopfilter selbst setzen
echo DDR5 / 0%% Finanzierung / Preis aufsteigend
echo ==========================================
.venv\Scripts\python.exe filter_einmal_einrichten.py
pause
