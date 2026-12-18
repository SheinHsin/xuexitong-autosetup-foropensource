@echo off
setlocal
cd /d "%~dp0app"
set "PYTHONUTF8=1"
set "PYTHONUNBUFFERED=1"
set "PY=py.exe -3"
where.exe py.exe >nul 2>&1
if errorlevel 1 set "PY=python.exe"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
%PY% model_setup.py
if errorlevel 1 echo Setup did not complete. See the message above.
pause
