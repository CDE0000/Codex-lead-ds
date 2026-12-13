@echo off
setlocal
set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
set "PROBE=import sys, tkinter, venv; sys.exit(sys.version_info[:2] != (3, 12))"
if not exist "%PY%" goto launcher
"%PY%" -I -c "%PROBE%" >nul 2>&1
if not errorlevel 1 goto run
:launcher
py.exe -3.12 -I -c "%PROBE%" >nul 2>&1
if errorlevel 1 goto fallback
py.exe -3.12 -B "%~dp0setup_windows.py" %*
exit /b %errorlevel%
:fallback
for /f "delims=" %%p in ('where python.exe 2^>nul ^| findstr /i /v "WindowsApps"') do (
    "%%p" -I -c "%PROBE%" >nul 2>&1
    if not errorlevel 1 (
        set "PY=%%p"
        goto run
    )
)
echo Install Python 3.12 with Tcl/Tk from https://www.python.org/downloads/windows/ and retry. 1>&2
if "%~1"=="" pause
exit /b 1
:run
"%PY%" -B "%~dp0setup_windows.py" %*
exit /b %errorlevel%
