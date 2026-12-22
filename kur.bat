@echo off
REM Dodi installer (Windows): double-click to run. Options: --yes --check --uninstall --lang en|tr
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 kurulum\kur.py %*
    goto son
)
where python >nul 2>nul
if %errorlevel%==0 (
    python kurulum\kur.py %*
    goto son
)
echo Python not found. To install it, run this in a command prompt:
echo     winget install -e --id Python.Python.3.12
echo or https://www.python.org/downloads/ (tick "Add python.exe to PATH" during setup)
:son
pause
