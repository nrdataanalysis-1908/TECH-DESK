@echo off
setlocal
title TECH-DESK | Automatic maintenance setup
cd /d "%~dp0"
echo ==================================================
echo   NR TECH - TECH-DESK
echo   First-run automatic maintenance setup
echo ==================================================
echo.
if not exist "%~dp0techdesk-maintenance.exe" (
  echo [ERROR] techdesk-maintenance.exe was not found.
  echo Download the official Windows portable package from GitHub Releases.
  pause
  exit /b 1
)
echo Configuring automatic TEMP and Recycle Bin cleanup...
echo Schedule: every 8 hours, for the current Windows user.
"%~dp0techdesk-maintenance.exe" --install-schedule
if errorlevel 1 (
  echo.
  echo [ERROR] Automatic maintenance could not be configured.
  pause
  exit /b 1
)
echo.
echo [OK] Maintenance is configured. Re-running this setup will update
echo the existing task; it will not create duplicate scheduled tasks.
if exist "%~dp0techdesk.exe" (
  start "TECH-DESK" "%~dp0techdesk.exe"
) else (
  echo [WARNING] techdesk.exe was not found. Setup is complete, but the menu
  echo is unavailable in this package.
  pause
)
exit /b 0
