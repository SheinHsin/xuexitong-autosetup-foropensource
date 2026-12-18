@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONUNBUFFERED=1"
set "PY=py.exe -3"
where.exe py.exe >nul 2>&1
if errorlevel 1 set "PY=python.exe"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if /i "%~1"=="setup" goto setup
if /i "%~1"=="selftest" goto selftest
if /i "%~1"=="panel" goto panel
%PY% app.py %*
exit /b %errorlevel%

:setup
%PY% app.py check
if errorlevel 1 exit /b 1
%PY% -c "import playwright.sync_api" 2>nul
if not errorlevel 1 goto browser
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
if not exist ".venv\Scripts\python.exe" exit /b 1
set "PY=.venv\Scripts\python.exe"
%PY% -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 exit /b 1
:browser
%PY% app.py doctor
if not "%errorlevel%"=="3" exit /b %errorlevel%
%PY% -m playwright install chromium
if errorlevel 1 exit /b 1
%PY% app.py doctor
exit /b %errorlevel%

:selftest
%PY% boot.py check
if errorlevel 1 exit /b 1
%PY% localtest.py
if errorlevel 1 exit /b 1
%PY% selftest.py
if errorlevel 1 exit /b 1
%PY% integration.py
exit /b %errorlevel%

:panel
%PY% boot.py %2
exit /b %errorlevel%
