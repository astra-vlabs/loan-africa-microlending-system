@echo off
rem ===========================================================================
rem  Loan Africa one-click launcher. Double-click it, or run .\start.bat in a terminal
rem  ("start" on its own is a built-in cmd command, so keep the leading .\).
rem
rem    .\start.bat               set up whatever is missing, then launch everything
rem    .\start.bat setup         (re)run the full setup only, do not launch
rem    .\start.bat demo          also load the demo portfolio (140 sample borrowers)
rem    .\start.bat stop          stop the running backend and frontend
rem    .\start.bat status        show what is set up and what is running
rem    options: --no-browser  --no-pause  --no-demo
rem
rem  First run: checks Python and Node.js, creates backend\.venv, installs the
rem  packages, installs the web app, writes backend\.env, prepares the database,
rem  trains the AI model, then starts the API (port 5000) and the web app (3000).
rem  Later runs only re-do a step whose inputs changed (for example a new
rem  requirements file); otherwise they go straight to launching.
rem ===========================================================================
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title Loan Africa launcher

set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
set "BACKEND=%ROOT%\backend"
set "FRONTEND=%ROOT%\frontend"
set "VENV=%BACKEND%\.venv"
set "VPY=%VENV%\Scripts\python.exe"
set "REQS=%BACKEND%\requirements-runtime.txt"
set "STATE=%ROOT%\.loan-africa"
set "LOGS=%ROOT%\logs"
set "API_URL=http://127.0.0.1:5000"
set "WEB_URL=http://localhost:3000"
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "PIP_NO_INPUT=1"

set "ACTION=start"
set "FORCE_SETUP=0"
set "DEMO=ask"
set "OPEN_BROWSER=1"
set "PAUSE_AT_END=1"

:parse_args
if "%~1"=="" goto args_done
set "ARG=%~1"
if /i "!ARG!"=="setup"        ( set "ACTION=setup" & set "FORCE_SETUP=1" & goto next_arg )
if /i "!ARG!"=="--setup"      ( set "ACTION=setup" & set "FORCE_SETUP=1" & goto next_arg )
if /i "!ARG!"=="demo"         ( set "DEMO=yes" & goto next_arg )
if /i "!ARG!"=="--demo"       ( set "DEMO=yes" & goto next_arg )
if /i "!ARG!"=="--no-demo"    ( set "DEMO=no" & goto next_arg )
if /i "!ARG!"=="stop"         ( set "ACTION=stop" & goto next_arg )
if /i "!ARG!"=="status"       ( set "ACTION=status" & goto next_arg )
if /i "!ARG!"=="--no-browser" ( set "OPEN_BROWSER=0" & goto next_arg )
if /i "!ARG!"=="--no-pause"   ( set "PAUSE_AT_END=0" & goto next_arg )
if /i "!ARG!"=="help"         ( set "ACTION=help" & goto next_arg )
if /i "!ARG!"=="/?"           ( set "ACTION=help" & goto next_arg )
echo  Unknown option "!ARG!" - ignored. Run ".\start.bat help" for the options.
:next_arg
shift
goto parse_args
:args_done

if not exist "%LOGS%" mkdir "%LOGS%" 2>nul
if not exist "%STATE%" mkdir "%STATE%" 2>nul
if not exist "%LOGS%" (
    echo  ERROR: cannot create "%LOGS%". Move the project to a folder you can write to.
    if "%PAUSE_AT_END%"=="1" pause
    exit /b 1
)

echo.
echo   ======================================================
echo     L O A N   A F R I C A   -   AI credit decisioning
echo   ======================================================

if /i "%ACTION%"=="help"   goto show_help
if /i "%ACTION%"=="stop"   goto do_stop
if /i "%ACTION%"=="status" goto do_status
call :log "---- start.bat %* ----"

rem ===========================================================================
rem  1. PREREQUISITES
rem ===========================================================================
call :step "1/7" "Checking prerequisites"

where curl >nul 2>&1
if errorlevel 1 (
    set "FAIL_TITLE=curl.exe was not found"
    set "FAIL_HINT=curl ships with Windows 10 (1803) and later. Update Windows, or install curl and add it to PATH."
    goto failed
)

where node >nul 2>&1
if errorlevel 1 (
    set "FAIL_TITLE=Node.js is not installed"
    set "FAIL_HINT=Install Node.js LTS (version 18 or newer) from https://nodejs.org, then run .\start.bat again."
    goto failed
)
set "NODEVER="
for /f "delims=" %%v in ('node -p "process.versions.node" 2^>nul') do set "NODEVER=%%v"
set "NODEMAJOR=0"
for /f "tokens=1 delims=." %%m in ("!NODEVER!") do set "NODEMAJOR=%%m"
if !NODEMAJOR! LSS 18 (
    set "FAIL_TITLE=Node.js !NODEVER! is too old"
    set "FAIL_HINT=Loan Africa needs Node.js 18 or newer. Install the LTS release from https://nodejs.org."
    goto failed
)
where npm >nul 2>&1
if errorlevel 1 (
    set "FAIL_TITLE=npm was not found"
    set "FAIL_HINT=npm comes with Node.js. Reinstall Node.js LTS from https://nodejs.org."
    goto failed
)
echo       Node.js !NODEVER!

rem The virtual environment's own Python is used once it exists and works.
set "VENV_OK=0"
if exist "%VPY%" (
    "%VPY%" -c "import sys" >nul 2>&1 && set "VENV_OK=1"
    if "!VENV_OK!"=="0" (
        echo       The Python environment in backend\.venv is broken ^(was Python moved or updated?^). It will be rebuilt.
        call :log "venv broken - rebuilding"
    )
)

set "SYSPY="
if "!VENV_OK!"=="0" call :find_python
if "!VENV_OK!"=="0" if not defined SYSPY (
    set "FAIL_TITLE=Python 3.10 or newer was not found"
    set "FAIL_HINT=Install Python 3.12 or 3.13 from https://www.python.org/downloads/ and tick 'Add python.exe to PATH', then run .\start.bat again."
    if defined OLDPY set "FAIL_HINT=Found !OLDPY!, which is too old. !FAIL_HINT!"
    goto failed
)
rem (Python output goes through a file: for /f cannot safely run a quoted path inside a block)
set "PYVER="
if "!VENV_OK!"=="1" (
    "%VPY%" -c "import sys;print(sys.version.split()[0])" > "%STATE%\pyver.txt" 2>nul
) else (
    !SYSPY! -c "import sys;print(sys.version.split()[0])" > "%STATE%\pyver.txt" 2>nul
)
if exist "%STATE%\pyver.txt" set /p PYVER=<"%STATE%\pyver.txt"
del "%STATE%\pyver.txt" >nul 2>&1
if "!VENV_OK!"=="1" (
    echo       Python !PYVER! ^(backend\.venv^)
) else (
    echo       Python !PYVER! ^(will create backend\.venv^)
)

rem ===========================================================================
rem  2. PYTHON PACKAGES
rem ===========================================================================
call :step "2/7" "Python environment and packages"
call :hash "%REQS%" REQ_HASH
if not defined REQ_HASH (
    set "FAIL_TITLE=backend\requirements-runtime.txt is missing"
    set "FAIL_HINT=Restore the file from the project, then run .\start.bat again."
    goto failed
)
set "PY_STAMP="
if exist "%STATE%\python.stamp" set /p PY_STAMP=<"%STATE%\python.stamp"
set "PY_CHANGED=0"

if "!VENV_OK!"=="0" (
    if exist "%VENV%" (
        rmdir /s /q "%VENV%" 2>nul
        if exist "%VENV%" (
            set "FAIL_TITLE=Could not remove the broken backend\.venv"
            set "FAIL_HINT=Close any program using it (run: .\start.bat stop), delete backend\.venv by hand, then run .\start.bat again."
            goto failed
        )
    )
    echo       Creating the virtual environment...
    !SYSPY! -m venv "%VENV%"
    if errorlevel 1 (
        set "FAIL_TITLE=Could not create the Python virtual environment"
        set "FAIL_HINT=Check that Python's venv module is installed and that there is free disk space."
        goto failed
    )
    if not exist "%VPY%" (
        set "FAIL_TITLE=The virtual environment has no python.exe"
        set "FAIL_HINT=Reinstall Python from https://www.python.org/downloads/ and run .\start.bat again."
        goto failed
    )
    set "PY_STAMP="
)

if "%FORCE_SETUP%"=="0" if "!PY_STAMP!"=="!REQ_HASH!" (
    echo       Packages are installed and up to date.
    goto python_done
)

echo       Installing Python packages. The first time this downloads about 300 MB
echo       ^(XGBoost, scikit-learn, pandas, SciPy, Flask^) and can take several minutes.
"%VPY%" -m pip install --upgrade pip --quiet >nul 2>&1
"%VPY%" -m pip install --prefer-binary --log "%LOGS%\pip.log" -r "%REQS%"
if errorlevel 1 (
    set "FAIL_TITLE=Installing the Python packages failed"
    set "FAIL_HINT=Check your internet connection (behind a proxy? set HTTPS_PROXY). Full log: logs\pip.log"
    set "FAIL_HINT2=If pip tried to compile a package, your Python may be too new for it: Python 3.12 or 3.13 is recommended."
    goto failed
)
"%VPY%" "%BACKEND%\bootstrap.py" verify
if errorlevel 1 (
    set "FAIL_TITLE=Python packages installed but could not be loaded"
    set "FAIL_HINT=Run: .\start.bat setup  to reinstall. If it persists, install the Microsoft Visual C++ Redistributable (x64)."
    goto failed
)
> "%STATE%\python.stamp" echo !REQ_HASH!
set "PY_CHANGED=1"
call :log "python packages installed"
:python_done

rem ===========================================================================
rem  3. WEB APP PACKAGES
rem ===========================================================================
call :step "3/7" "Web app packages"
call :hash "%FRONTEND%\package-lock.json" LOCK_HASH
if not defined LOCK_HASH call :hash "%FRONTEND%\package.json" LOCK_HASH
set "NODE_STAMP="
if exist "%STATE%\node.stamp" set /p NODE_STAMP=<"%STATE%\node.stamp"
set "WANT_STAMP=!LOCK_HASH!-node!NODEMAJOR!"

if "%FORCE_SETUP%"=="0" if "!NODE_STAMP!"=="!WANT_STAMP!" if exist "%FRONTEND%\node_modules\.bin\react-scripts.cmd" (
    echo       Packages are installed and up to date.
    goto node_done
)

rem Already installed and consistent with package.json? Then just record it.
if exist "%FRONTEND%\node_modules\.bin\react-scripts.cmd" (
    pushd "%FRONTEND%"
    call npm ls --depth=0 >nul 2>&1
    set "NPM_LS=!errorlevel!"
    popd
    if "!NPM_LS!"=="0" (
        echo       Existing packages match package.json.
        > "%STATE%\node.stamp" echo !WANT_STAMP!
        goto node_done
    )
)

rem node_modules is about to be replaced: a running dev server would lock its files
call :web_is_ours
if "!WEB_OURS!"=="1" (
    echo       Stopping the running web app so its packages can be updated...
    call :stop_web
)
echo       Installing web app packages ^(first time: a few minutes^)...
pushd "%FRONTEND%"
if exist package-lock.json (
    call npm ci --no-audit --no-fund
    if errorlevel 1 (
        echo       npm ci failed - retrying with npm install...
        call npm install --no-audit --no-fund
    )
) else (
    call npm install --no-audit --no-fund
)
set "NPM_RC=!errorlevel!"
popd
if not "!NPM_RC!"=="0" (
    set "FAIL_TITLE=Installing the web app packages failed"
    set "FAIL_HINT=Check your internet connection. If files were locked, run: .\start.bat stop  and try again."
    set "FAIL_HINT2=npm prints the path of its detailed log just above this message."
    goto failed
)
if not exist "%FRONTEND%\node_modules\.bin\react-scripts.cmd" (
    set "FAIL_TITLE=react-scripts is missing after npm install"
    set "FAIL_HINT=Delete frontend\node_modules and run: .\start.bat setup"
    goto failed
)
> "%STATE%\node.stamp" echo !WANT_STAMP!
call :log "node packages installed"
:node_done

rem ===========================================================================
rem  4. CONFIGURATION
rem ===========================================================================
call :step "4/7" "Configuration"
if exist "%BACKEND%\.env" (
    findstr /b /c:"SECRET_KEY=" "%BACKEND%\.env" >nul 2>&1
    if errorlevel 1 (
        call :new_secret
        if not defined NEWKEY (
            set "FAIL_TITLE=Could not generate a secret key"
            set "FAIL_HINT=The Python environment is not working. Run: .\start.bat setup"
            goto failed
        )
        >> "%BACKEND%\.env" echo SECRET_KEY=!NEWKEY!
        echo       Added a SECRET_KEY to backend\.env
    ) else (
        echo       backend\.env present.
    )
) else (
    call :new_secret
    if not defined NEWKEY (
        set "FAIL_TITLE=Could not generate a secret key"
        set "FAIL_HINT=The Python environment is not working. Run: .\start.bat setup"
        goto failed
    )
    (
        echo # Created by .\start.bat - development settings
        echo FLASK_ENV=development
        echo FLASK_APP=wsgi_with_postgres.py
        echo SECRET_KEY=!NEWKEY!
    ) > "%BACKEND%\.env"
    echo       Created backend\.env with a new random SECRET_KEY.
    call :log "created backend\.env"
)

rem ===========================================================================
rem  5. DATABASE AND AI MODEL
rem ===========================================================================
call :step "5/7" "Database and AI engine"
set "NEED_INIT=0"
if not exist "%STATE%\db.stamp" set "NEED_INIT=1"
if "%FORCE_SETUP%"=="1" set "NEED_INIT=1"
if "!PY_CHANGED!"=="1" set "NEED_INIT=1"
if not exist "%BACKEND%\instance\ai_credit_model.joblib" set "NEED_INIT=1"
if "!NEED_INIT!"=="0" (
    echo       Already prepared.
    goto init_done
)
pushd "%BACKEND%"
"%VPY%" bootstrap.py init
set "INIT_RC=!errorlevel!"
popd
if not "!INIT_RC!"=="0" (
    set "FAIL_TITLE=Preparing the database or AI model failed"
    set "FAIL_HINT=The ERROR line above explains why. Fix it, then run: .\start.bat setup"
    goto failed
)
> "%STATE%\db.stamp" echo prepared %date% %time%
call :log "database and AI model prepared"
:init_done

rem ===========================================================================
rem  6. DEMO DATA (optional)
rem ===========================================================================
call :step "6/7" "Demo data"
set "LOAD_DEMO=0"
if /i "%DEMO%"=="yes" set "LOAD_DEMO=1"
if /i "%DEMO%"=="ask" if not exist "%STATE%\setup.ok" (
    pushd "%BACKEND%"
    "%VPY%" bootstrap.py hasdemo >nul 2>&1
    set "HAS_DEMO=!errorlevel!"
    popd
    if not "!HAS_DEMO!"=="0" (
        echo       Load a demo portfolio ^(140 sample borrowers, 15 months of loans^) so the
        echo       dashboards have data? Choose N for a clean system. Defaults to N in 20 seconds.
        choice /c YN /t 20 /d N /m "      Load demo data"
        if "!errorlevel!"=="1" set "LOAD_DEMO=1"
    )
)
if "!LOAD_DEMO!"=="1" (
    echo       Loading the demo portfolio ^(1-3 minutes^)...
    pushd "%BACKEND%"
    "%VPY%" bootstrap.py demo
    set "DEMO_RC=!errorlevel!"
    popd
    if not "!DEMO_RC!"=="0" (
        set "FAIL_TITLE=Loading the demo portfolio failed"
        set "FAIL_HINT=The ERROR line above explains why. The rest of the system is set up: run .\start.bat to launch without demo data."
        goto failed
    )
    call :log "demo portfolio loaded"
) else (
    echo       Skipped. Load it any time with: .\start.bat demo
)

set "DID_SETUP=0"
if not exist "%STATE%\setup.ok" set "DID_SETUP=1"
if "%FORCE_SETUP%"=="1" set "DID_SETUP=1"
if "!PY_CHANGED!"=="1" set "DID_SETUP=1"
if "!NEED_INIT!"=="1" set "DID_SETUP=1"
if "!DID_SETUP!"=="1" > "%STATE%\setup.ok" echo Setup completed %date% %time%
if /i "%ACTION%"=="setup" (
    echo.
    echo   Setup complete. Run .\start.bat to launch Loan Africa.
    call :log "setup complete (setup only)"
    goto finish_ok
)

rem ===========================================================================
rem  7. LAUNCH
rem ===========================================================================
call :step "7/7" "Starting Loan Africa"
call :write_runners

rem ---- API (port 5000) ----
call :http_code "%API_URL%/health" API_CODE
if "!API_CODE!"=="200" (
    echo       API is already running on port 5000.
    goto api_ready
)
call :port_pid 5000 API_PID
if defined API_PID (
    set "FAIL_TITLE=Port 5000 is in use by another program (PID !API_PID!)"
    set "FAIL_HINT=Close that program, or if it is an old Loan Africa API, run: .\start.bat stop"
    goto failed
)
if exist "%LOGS%\backend.log" move /y "%LOGS%\backend.log" "%LOGS%\backend.previous.log" >nul 2>&1
start "Loan Africa API - port 5000" /min "%STATE%\run-backend.cmd"
echo       Starting the API...
call :wait_http "%API_URL%/health" 120 API_CODE
if not "!API_CODE!"=="200" (
    echo.
    echo       Last lines of logs\backend.log:
    call :tail "%LOGS%\backend.log"
    set "FAIL_TITLE=The API did not start (last status: !API_CODE!)"
    set "FAIL_HINT=See the log lines above and logs\backend.log. Fix the problem, then run .\start.bat again."
    goto failed
)
echo       API is up: %API_URL%
:api_ready

rem ---- Web app (port 3000) ----
call :web_is_ours
if "!WEB_OURS!"=="1" (
    echo       Web app is already running on port 3000.
    goto web_ready
)
call :port_pid 3000 WEB_PID
if defined WEB_PID (
    set "FAIL_TITLE=Port 3000 is in use by another program (PID !WEB_PID!)"
    set "FAIL_HINT=Close that program, then run .\start.bat again."
    goto failed
)
if exist "%LOGS%\frontend.log" move /y "%LOGS%\frontend.log" "%LOGS%\frontend.previous.log" >nul 2>&1
start "Loan Africa Web - port 3000" /min "%STATE%\run-frontend.cmd"
echo       Starting the web app ^(compiling: about 30-90 seconds^)...
call :wait_web 300
if not "!WEB_OURS!"=="1" (
    echo.
    echo       Last lines of logs\frontend.log:
    call :tail "%LOGS%\frontend.log"
    set "FAIL_TITLE=The web app did not start"
    set "FAIL_HINT=See the log lines above and logs\frontend.log. Fix the problem, then run .\start.bat again."
    goto failed
)
:web_ready

set "SETUP_NOTE="
for /f "delims=" %%s in ('curl -s -m 5 "%API_URL%/api/auth/setup-status" 2^>nul ^| findstr /c:"true"') do set "SETUP_NOTE=1"
if "%OPEN_BROWSER%"=="1" start "" "%WEB_URL%"
call :log "launched"

echo.
echo   ======================================================
echo     Loan Africa is running
echo   ------------------------------------------------------
echo     Staff app         %WEB_URL%
echo     Borrower portal   %WEB_URL%/track
echo     API               %API_URL%
if defined SETUP_NOTE echo     First visit: create the Administrator account.
echo.
echo     The API and web app run in two minimised windows.
echo     Logs:  logs\backend.log   logs\frontend.log
echo     Stop:  .\start.bat stop   ^(or close those two windows^)
echo   ======================================================
goto finish_ok

rem ===========================================================================
rem  STOP / STATUS / HELP
rem ===========================================================================
:do_stop
echo.
echo   Stopping Loan Africa...
call :stop_api
call :stop_web
call :log "stopped"
echo   Stopped.
goto finish_ok

:do_status
echo.
if exist "%STATE%\setup.ok" ( set /p SETUP_LINE=<"%STATE%\setup.ok" ) else ( set "SETUP_LINE=Setup has not been run yet" )
echo     Setup     !SETUP_LINE!
if exist "%VPY%" ( echo     Python    backend\.venv present ) else ( echo     Python    backend\.venv missing )
if exist "%FRONTEND%\node_modules\.bin\react-scripts.cmd" ( echo     Web pkgs  installed ) else ( echo     Web pkgs  missing )
call :http_code "%API_URL%/health" API_CODE
if "!API_CODE!"=="200" ( echo     API       running at %API_URL% ) else ( echo     API       not running )
call :web_is_ours
if "!WEB_OURS!"=="1" ( echo     Web app   running at %WEB_URL% ) else ( echo     Web app   not running )
goto finish_ok

:show_help
echo.
echo     .\start.bat               set up whatever is missing, then launch
echo     .\start.bat setup         re-run the full setup ^(no launch^)
echo     .\start.bat demo          also load the demo portfolio
echo     .\start.bat stop          stop the API and the web app
echo     .\start.bat status        what is set up and running
echo     Options: --no-browser  --no-pause  --no-demo
goto finish_ok

rem ===========================================================================
rem  EXIT PATHS
rem ===========================================================================
:failed
echo.
echo   ======================================================================
echo     FAILED: !FAIL_TITLE!
echo   ----------------------------------------------------------------------
echo     !FAIL_HINT!
if defined FAIL_HINT2 echo     !FAIL_HINT2!
echo.
echo     Launcher log: logs\launcher.log
echo   ======================================================================
call :log "FAILED: !FAIL_TITLE! - !FAIL_HINT!"
if "%PAUSE_AT_END%"=="1" pause
endlocal
exit /b 1

:finish_ok
echo.
if "%PAUSE_AT_END%"=="1" (
    echo   Press any key to close this window. Loan Africa keeps running.
    pause >nul
)
endlocal
exit /b 0

rem ===========================================================================
rem  HELPERS
rem ===========================================================================
:log
>> "%LOGS%\launcher.log" echo [%date% %time%] %~1
exit /b 0

:step
echo.
echo   [%~1] %~2
call :log "%~1 %~2"
exit /b 0

:find_python
rem Sets SYSPY to a Python 3.10+ command, or OLDPY to the version of a too-old one.
set "SYSPY="
set "OLDPY="
for %%P in (python python3) do (
    if not defined SYSPY (
        %%P -c "import sys; raise SystemExit(0 if sys.version_info[:2] >= (3, 10) else 1)" >nul 2>&1
        if !errorlevel! EQU 0 (
            set "SYSPY=%%P"
        ) else (
            for /f "delims=" %%v in ('%%P --version 2^>nul') do if not defined OLDPY set "OLDPY=%%v"
        )
    )
)
if not defined SYSPY (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info[:2] >= (3, 10) else 1)" >nul 2>&1
    if !errorlevel! EQU 0 set "SYSPY=py -3"
)
exit /b 0

:new_secret
rem NEWKEY = 64 random hex characters from Python's secrets module
set "NEWKEY="
"%VPY%" -c "import secrets;print(secrets.token_hex(32))" > "%STATE%\key.txt" 2>nul
if exist "%STATE%\key.txt" set /p NEWKEY=<"%STATE%\key.txt"
del "%STATE%\key.txt" >nul 2>&1
exit /b 0

:hash
rem :hash <file> <var>  -> SHA-256 of the file, or empty if it does not exist
set "%~2="
set "_H="
if not exist "%~1" exit /b 0
for /f "skip=1 delims=" %%h in ('certutil -hashfile "%~1" SHA256 2^>nul') do if not defined _H set "_H=%%h"
if defined _H set "%~2=!_H: =!"
exit /b 0

:http_code
rem :http_code <url> <var>  -> HTTP status, or 000 if nothing answers
set "%~2=000"
for /f "delims=" %%c in ('curl -s -o nul -m 4 -w "%%{http_code}" "%~1" 2^>nul') do set "%~2=%%c"
exit /b 0

:wait_http
rem :wait_http <url> <seconds> <var>  -> waits (wall clock) for HTTP 200
call :now_s _T0
:wait_http_loop
call :http_code "%~1" %~3
if "!%~3!"=="200" exit /b 0
call :elapsed_s _T0 _DT
if !_DT! GEQ %~2 exit /b 1
call :sleep 2
goto wait_http_loop

:now_s
rem :now_s <var>  -> seconds since midnight (works with ':' '.' or ',' separators)
set "_NOW=%time: =0%"
for /f "tokens=1-3 delims=:.," %%a in ("!_NOW!") do set /a "%~1=(1%%a-100)*3600+(1%%b-100)*60+(1%%c-100)"
exit /b 0

:elapsed_s
rem :elapsed_s <startvar> <outvar>  (handles midnight)
call :now_s _TN
set /a "%~2=_TN-!%~1!"
if !%~2! LSS 0 set /a "%~2+=86400"
exit /b 0

:web_is_ours
rem WEB_OURS=1 if port 3000 serves the Loan Africa web app
set "WEB_OURS=0"
curl -s -m 4 "%WEB_URL%" 2>nul | findstr /c:"<title>Loan Africa" >nul 2>&1
if not errorlevel 1 set "WEB_OURS=1"
exit /b 0

:wait_web
call :now_s _W0
:wait_web_loop
call :web_is_ours
if "!WEB_OURS!"=="1" exit /b 0
call :elapsed_s _W0 _WDT
if !_WDT! GEQ %~1 exit /b 1
rem give up early if the dev server window has already exited with an error
findstr /c:"Failed to compile" /c:"ERR!" /c:"Something is already running" "%LOGS%\frontend.log" >nul 2>&1
if not errorlevel 1 exit /b 1
call :sleep 3
goto wait_web_loop

:port_pid
rem :port_pid <port> <var>  -> PID listening on the port, or empty
set "%~2="
for /f "tokens=5" %%p in ('netstat -ano -p tcp 2^>nul ^| findstr /r /c:":%~1 .*LISTENING"') do if not defined %~2 set "%~2=%%p"
exit /b 0

:stop_api
taskkill /FI "WINDOWTITLE eq Loan Africa API*" /T /F >nul 2>&1
call :http_code "%API_URL%/health" _CODE
if "!_CODE!"=="200" (
    call :port_pid 5000 _PID
    if defined _PID taskkill /PID !_PID! /T /F >nul 2>&1
)
call :port_pid 5000 _PID
if defined _PID (
    call :http_code "%API_URL%/health" _CODE
    if "!_CODE!"=="200" taskkill /PID !_PID! /T /F >nul 2>&1
)
exit /b 0

:stop_web
taskkill /FI "WINDOWTITLE eq Loan Africa Web*" /T /F >nul 2>&1
call :web_is_ours
if "!WEB_OURS!"=="1" (
    call :port_pid 3000 _PID
    if defined _PID taskkill /PID !_PID! /T /F >nul 2>&1
)
call :sleep 1
exit /b 0

:sleep
rem :sleep <seconds>  (ping-based: timeout.exe refuses to run without a console)
set /a "_N=%~1+1"
ping -n !_N! 127.0.0.1 >nul 2>&1
exit /b 0

:tail
if not exist "%~1" ( echo         ^(no log yet^) & exit /b 0 )
powershell -NoProfile -Command "Get-Content -LiteralPath '%~1' -Tail 25 | ForEach-Object { '        ' + $_ }" 2>nul
exit /b 0

:write_runners
rem Small scripts that run each service in its own window, with output to logs\
(
    echo @echo off
    echo title Loan Africa API - port 5000
    echo set "PYTHONUTF8=1"
    echo set "PYTHONIOENCODING=utf-8"
    echo cd /d "%BACKEND%"
    echo "%VPY%" -u wsgi_with_postgres.py ^>^> "%LOGS%\backend.log" 2^>^&1
) > "%STATE%\run-backend.cmd"
(
    echo @echo off
    echo title Loan Africa Web - port 3000
    echo set "BROWSER=none"
    echo set "PORT=3000"
    echo cd /d "%FRONTEND%"
    echo call npm start ^>^> "%LOGS%\frontend.log" 2^>^&1
) > "%STATE%\run-frontend.cmd"
exit /b 0
