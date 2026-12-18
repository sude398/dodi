@echo off
REM Dodi kurulumu (Windows): iki kez tiklayarak calistir. Secenekler: --evet --kontrol --kaldir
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
echo Python bulunamadi. Kurmak icin bir komut istemcisinde:
echo     winget install -e --id Python.Python.3.12
echo ya da https://www.python.org/downloads/ (kurarken "Add python.exe to PATH" isaretli olsun)
:son
pause
