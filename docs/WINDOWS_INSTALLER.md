# TECH-DESK Windows installer

The standalone Windows installer is intended for end users who do not have Python or pip installed.

## What it installs

- `TECH-DESK.exe`: the terminal application.
- `TECH-DESK-Dashboard.exe`: the local PySide6 monitoring dashboard.
- Start Menu shortcuts for both applications.
- An optional desktop shortcut for the terminal.

Both applications are packaged with their Python runtime and required dependencies. The end user does not need to install Python, pip, or project dependencies.

## Build

The GitHub Actions workflow `.github/workflows/windows-installer.yml` builds and tests the applications on Windows, then packages them with Inno Setup.

Run the workflow manually from the Actions tab, or push a change to the configured feature branch. Download the `TECH-DESK-Windows-<commit>` artifact from the completed workflow run.

The artifact contains the installer and the two standalone executables.

## Install and launch

Run `TECH-DESK-Setup-0.1.1.exe` and follow the installer. The installer creates Start Menu shortcuts and can optionally create a desktop shortcut.

The terminal's option 37 launches the dashboard executable installed beside it. The dashboard can also be opened directly from its Start Menu shortcut.

## Developer distribution

The PyPI package remains available for Python developers. The standalone Windows installer is a separate distribution channel and does not replace `pip install`.
