@echo off
rem Starts the GPU worker: tests of the page run on this computer's graphics card (tools\gpu\worker.py).
rem The first start makes a Python environment in the folder .venv here; nothing is installed outside this folder.
setlocal
cd /d "%~dp0"
title Szechenyi GPU worker
set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY (where python >nul 2>nul && set PY=python)
if not defined PY goto nopython
if exist ".venv\kit2.ok" goto run
echo One-time set-up in %cd%\.venv (about a minute) ...
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
if not exist ".venv\Scripts\python.exe" goto nopython
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check playwright numpy opencv-python-headless imageio-ffmpeg
if errorlevel 1 goto failed
echo ok> ".venv\kit2.ok"
:run
".venv\Scripts\python.exe" tools\gpu\worker.py
goto end
:nopython
echo.
echo Python 3 was not found. Install it (python.org, or in a terminal: winget install Python.Python.3.12), then start this file again.
goto end
:failed
echo.
echo The packages could not be installed (no network?). Start this file again to retry.
:end
echo.
pause
