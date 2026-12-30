@echo off
setlocal
call "%~dp0..\..\py.cmd" "%~dp0preview_server.py"
exit /b %errorlevel%
