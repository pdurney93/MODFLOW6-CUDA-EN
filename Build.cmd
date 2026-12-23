@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if "%~1"=="" (
    echo Usage: Build.cmd "path\to\modflow6-6.8.2.zip"
    exit /b 1
)
set "PATH=%~dp0.venv\Scripts;%PATH%"
set "PYTHONPATH="
set "PYTHONHOME="
".venv\Scripts\python.exe" -E -s -X utf8 native\build.py "%~f1"
exit /b %ERRORLEVEL%
