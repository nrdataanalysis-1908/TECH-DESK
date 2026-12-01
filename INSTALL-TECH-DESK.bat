@echo off
setlocal
title TECH-DESK | Setup and automatic maintenance
cd /d "%~dp0"
echo ================================================
echo   NR TECH - TECH-DESK INSTALLER
echo ================================================
echo.
where py >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Python 3.11+ is required for source installation.
  echo Install Python from https://www.python.org/downloads/ and retry.
  pause
  exit /b 1
)
py -m pip install --upgrade pip
if errorlevel 1 goto failed
py -m pip install -e ".[desktop]"
if errorlevel 1 goto failed
echo.
echo Registering automatic TEMP and Recycle Bin cleanup every 8 hours...
py -m techdesk.maintenance --install-schedule
if errorlevel 1 goto failed
echo.
echo [OK] TECH-DESK installed and automatic maintenance configured.
start "TECH-DESK" techdesk-gui
exit /b 0
:failed
echo.
echo [ERROR] Setup did not finish. Review the messages above.
pause
exit /b 1
