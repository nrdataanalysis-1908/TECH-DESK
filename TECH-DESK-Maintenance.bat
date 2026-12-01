@echo off
setlocal
title TECH-DESK - Manual maintenance
cd /d "%~dp0"
if exist "%~dp0techdesk-maintenance.exe" (
  "%~dp0techdesk-maintenance.exe" %*
) else if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m techdesk.maintenance %*
) else (
  py -m techdesk.maintenance %*
)
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" echo [WARNING] Maintenance returned an error. Check the maintenance log.
if "%~1"=="" pause
exit /b %RESULT%
