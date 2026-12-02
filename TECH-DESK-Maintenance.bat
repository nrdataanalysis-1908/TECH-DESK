@echo off
setlocal
title TECH-DESK | Manual maintenance
cd /d "%~dp0"
if not exist "%~dp0techdesk-maintenance.exe" (
  echo [ERROR] techdesk-maintenance.exe was not found.
  echo Download the official Windows portable package from GitHub Releases.
  pause
  exit /b 1
)
"%~dp0techdesk-maintenance.exe" %*
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" echo [WARNING] Maintenance returned an error. Check the maintenance log.
if "%~1"=="" pause
exit /b %RESULT%
