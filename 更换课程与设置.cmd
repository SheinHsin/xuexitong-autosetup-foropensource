@echo off
setlocal
cd /d "%~dp0app"
call dot.cmd panel settings
if not errorlevel 1 exit /b 0
echo Launch failed. Checking the local environment...
call dot.cmd setup
if errorlevel 1 goto fail
call dot.cmd panel settings
if not errorlevel 1 exit /b 0
:fail
echo Could not open the player. Please run the included offline test.
pause
exit /b 1
