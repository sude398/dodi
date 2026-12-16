@echo off
REM Dodi - Windows baslatici. Ilk kurulum icin: kurulum_windows.bat
cd /d "%~dp0"
start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0dodi_gui.py"
