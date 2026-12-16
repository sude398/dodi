@echo off
REM Dodi - Windows ilk kurulum (bir kez calistir)
cd /d "%~dp0"
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
echo Kurulum tamam. Dodi_Baslat.bat ile acabilirsin.
pause
