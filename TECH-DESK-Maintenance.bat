@echo off
setlocal
title TECH-DESK | Maintenance
cd /d "%~dp0"
if not exist "%~dp0techdesk.exe" (
  echo [ERROR] techdesk.exe was not found.
  echo Download the official Windows portable package from GitHub Releases.
  pause
  exit /b 1
)
"%~dp0techdesk.exe" --maintenance-menu
exit /b %ERRORLEVEL%
