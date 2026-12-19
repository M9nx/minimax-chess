@echo off
setlocal
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 "%~dp0setup" %*
    exit /b %errorlevel%
)
where python >nul 2>nul
if %errorlevel%==0 (
    python "%~dp0setup" %*
    exit /b %errorlevel%
)
echo Error: Python 3.11+ was not found on PATH. Install it from https://www.python.org/downloads/
exit /b 1
