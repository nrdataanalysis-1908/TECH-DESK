@echo off
setlocal
title TECH-DESK | Remove automatic maintenance
cd /d "%~dp0"
echo ==================================================
echo   NR TECH - Remove scheduled maintenance
echo ==================================================
echo.
if not exist "%~dp0techdesk-maintenance.exe" (
  echo [ERROR] techdesk-maintenance.exe was not found.
  echo The scheduled task was not changed.
  pause
  exit /b 1
)
"%~dp0techdesk-maintenance.exe" --remove-schedule
if errorlevel 1 (
  echo [ERROR] Could not remove the scheduled task.
  pause
  exit /b 1
)
set "RUNTIME=%LOCALAPPDATA%\NRTech\TechDesk\bin\techdesk-maintenance.exe"
if exist "%RUNTIME%" del /f /q "%RUNTIME%" >nul 2>&1
echo.
echo [OK] Automatic maintenance has been removed for this Windows user.
echo Existing maintenance logs were preserved.
pause
exit /b 0
