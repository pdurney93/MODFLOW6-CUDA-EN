@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PYTHONPATH="
set "PYTHONHOME="
if not exist ".venv\Scripts\python.exe" (
    py -3.11 -m venv .venv || goto fail
)
set "PATH=%~dp0.venv\Scripts;%PATH%"
python -E -s -c "import sys,tkinter;sys.exit(sys.version_info[:2]!=(3,11) or sys.maxsize<=2**32)" || goto fail
python -E -s -m pip install --only-binary=:all: -r requirements.txt -r requirements-build.txt || goto fail
python -E -s -m pip install --only-binary=:all: torch==2.5.1+cu121 --index-url https://download.pytorch.org/whl/cu121 || goto fail
python -E -s -m pip check || goto fail
if not exist "bin" mkdir bin
if not "%~1"=="" (
    python -E -s -X utf8 native\build.py "%~f1" || goto fail
) else (
    echo Native build skipped. Run Build.cmd with the MODFLOW 6.8.2 source ZIP.
)
echo See README.md for external programs in bin. Run Check.cmd before use.
exit /b 0
:fail
echo Setup failed. See the error above. Use Python 3.11 x64 with Tk.
pause
exit /b 1
