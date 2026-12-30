@echo off
setlocal
set "PYTHONUTF8=1"
if exist "%~dp0config\local.cmd" call "%~dp0config\local.cmd"
if defined ABQ_PYTHON goto launch
where python.exe >nul 2>nul
if not errorlevel 1 set "ABQ_PYTHON=python.exe"
if defined ABQ_PYTHON goto launch
where py.exe >nul 2>nul
if errorlevel 1 (
  echo Set ABQ_PYTHON to your Python 3 executable. See config\README.md. 1>&2
  exit /b 2
)
py.exe -3 %*
exit /b %errorlevel%
:launch
"%ABQ_PYTHON%" %*
exit /b %errorlevel%
