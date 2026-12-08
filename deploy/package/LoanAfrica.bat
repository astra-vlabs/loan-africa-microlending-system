@echo off
rem ===========================================================================
rem  Loan Africa - production launcher. Double-click to start the system.
rem
rem    LoanAfrica.bat               start (first start also prepares the database)
rem    LoanAfrica.bat stop          stop the API and the web app
rem    LoanAfrica.bat status        show what is running
rem    LoanAfrica.bat demo          load the demo portfolio, then start
rem    LoanAfrica.bat reset-admin   reset an Administrator password
rem    options: --no-browser  --no-pause
rem
rem  Everything it needs is in this folder (runtime\ is a private copy of Python);
rem  nothing has to be installed. Settings: config\settings.ini
rem ===========================================================================
setlocal
cd /d "%~dp0"
title Loan Africa

if not exist "%~dp0runtime\python.exe" goto missing_runtime
if not exist "%~dp0app\ctl.pyc" goto missing_runtime

"%~dp0runtime\python.exe" -X utf8 -m ctl %*
set "RC=%ERRORLEVEL%"
if %RC% LSS 0 goto runtime_failed
if %RC% GEQ 3 goto runtime_failed
exit /b %RC%

:missing_runtime
echo.
echo   ERROR: this copy of Loan Africa is incomplete (runtime\python.exe or app\ctl.pyc is missing).
echo   Extract the whole package to a folder first - do not run it from inside the zip file.
echo.
pause
exit /b 1

:runtime_failed
echo.
echo   ERROR: the bundled runtime could not run (exit code %RC%).
echo   Make sure the whole folder was extracted, and that antivirus software has not
echo   quarantined files in the runtime folder.
echo.
pause
exit /b 1
