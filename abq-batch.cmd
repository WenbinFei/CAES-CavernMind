@echo off
rem abq-batch - batch build / approve / run on top of a proven Abaqus model.
rem Usage: <workspace>\abq-batch.cmd <baseline|plan|build|approve|run|retry|recheck|next|status|report|abort> ...
rem Python launcher: <workspace>\py.cmd (points at the local python.exe). Configure ABQ_PYTHON or config/local.cmd.
setlocal
set "PYTHONUTF8=1"
call "%~dp0py.cmd" "%~dp0tools\batch\abq_batch.py" %*
exit /b %errorlevel%
