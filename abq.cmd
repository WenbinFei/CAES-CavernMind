@echo off
rem abq - Abaqus toolbox entry point. Usage: <workspace>\abq.cmd <command> [args]   (abq.cmd -h for the list)
rem Python launcher: <workspace>\py.cmd (points at the local python.exe). Configure ABQ_PYTHON or config/local.cmd.
setlocal
set "PYTHONUTF8=1"
call "%~dp0py.cmd" "%~dp0tools\abq\abq.py" %*
exit /b %errorlevel%
