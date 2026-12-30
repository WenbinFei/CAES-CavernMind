@echo off
rem Installs the Abaqus review-gate plugin into your DeepSeek Harness *desktop* profile.
rem What it changes: adds one dependency + one bundle entry to %USERPROFILE%\.dsh\profiles\desktop\package.json
rem (a backup is written next to it first). Restart DeepSeek Harness afterwards.
rem To remove it later:  dsh.cmd plugin --profile desktop remove @local/abq-gate
setlocal

set "PROFILE=%USERPROFILE%\.dsh\profiles\desktop"
if not exist "%PROFILE%\package.json" (
  echo Desktop profile not found at %PROFILE%
  exit /b 1
)

rem Locate dsh.cmd: DSH_CLI -> common install locations -> PATH (no hard-coded machine path)
if not defined DSH_CLI if exist "%LOCALAPPDATA%\Programs\DeepSeek Harness\resources\runtime\cli\bin\dsh.cmd" set "DSH_CLI=%LOCALAPPDATA%\Programs\DeepSeek Harness\resources\runtime\cli\bin\dsh.cmd"
if not defined DSH_CLI for /f "delims=" %%P in ('where dsh.cmd 2^>nul') do set "DSH_CLI=%%P"
if not defined DSH_CLI (
  echo dsh.cmd not found. Set DSH_CLI to your DeepSeek Harness dsh.cmd and re-run,
  echo or install the plugin with: dsh plugin --profile desktop add "link:%~dp0abq-gate"
  exit /b 1
)
echo Using DSH CLI: %DSH_CLI%

copy /y "%PROFILE%\package.json" "%PROFILE%\package.json.before-abq-gate" >nul
call "%DSH_CLI%" plugin --profile desktop add "link:%~dp0abq-gate"
if errorlevel 1 (
  echo Install failed. Your profile backup is %PROFILE%\package.json.before-abq-gate
  exit /b 1
)
echo.
echo Installed. Close and reopen DeepSeek Harness to load the plugin.
echo It only acts in workspaces whose .abq\config.json has "gate": "human".
