@echo off
setlocal
cd /d "%~dp0"
if exist "%~dp0TECH-DESK.exe" (
  start "TECH-DESK" "%~dp0TECH-DESK.exe"
  exit /b 0
)
where techdesk-gui >nul 2>&1
if not errorlevel 1 (
  start "TECH-DESK" techdesk-gui
  exit /b 0
)
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m techdesk.ui.app
) else (
  py -m techdesk.ui.app
)
if errorlevel 1 pause
