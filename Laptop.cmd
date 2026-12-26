@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Creating an isolated Python 3.11 environment...
  py -3.11 -m venv .venv
  if errorlevel 1 goto failed
)
if not exist ".venv\ready-v1" (
  .venv\Scripts\python.exe -m pip install -r requirements.txt
  if errorlevel 1 goto failed
  .venv\Scripts\python.exe -m pip check
  if errorlevel 1 goto failed
  echo ok>.venv\ready-v1
)
powershell.exe -NoProfile -File ".\Collect.ps1"
if errorlevel 1 goto failed
.venv\Scripts\python.exe health.py
if errorlevel 1 goto failed
start "" "%LOCALAPPDATA%\DeviceHealthAI\health-output\report.html"
exit /b 0
:failed
echo No new report opened. Check Python 3.11, network during setup, and PowerShell policy. See README.md.
pause
exit /b 1
