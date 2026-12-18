@echo off
setlocal
cd /d "%~dp0app"
call dot.cmd setup
if errorlevel 1 goto fail
call dot.cmd selftest
if errorlevel 1 goto fail
echo.
echo ALL TESTS PASSED. No real course was opened.
pause
exit /b 0
:fail
echo Self-test failed. Check the last error above.
pause
exit /b 1
