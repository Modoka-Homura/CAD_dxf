@echo off
setlocal
cd /d "%~dp0"
set "PY=.venv52\Scripts\python.exe"
set PYTHONUTF8=1
if not exist "%PY%" py -3.12 -m venv .venv52
"%PY%" -c "import ezdxf,numpy,scipy,PIL" 2>nul
if errorlevel 1 (
 "%PY%" -m pip install -r requirements.txt || goto fail
)
set "ACTION=start"
set /p "ACTION=start / review / retry / status [start]: "
set /p "CASE=Case folder (NEW for start): "
if not defined CASE goto fail
set "CASE=%CASE:"=%"
if /i "%ACTION%"=="status" (
 "%PY%" tracecad.py status "%CASE%"
 goto done
)
set /p "JSON=Response JSON: "
if not defined JSON goto fail
set "JSON=%JSON:"=%"
if /i "%ACTION%"=="start" goto first
if /i "%ACTION%"=="review" goto vote
if /i "%ACTION%"=="retry" goto retry
goto fail
:first
set /p "JOB=Input job folder from START_52: "
if not defined JOB goto fail
set "JOB=%JOB:"=%"
"%PY%" tracecad.py start "%CASE%" "%JSON%" --job "%JOB%"
goto done
:vote
"%PY%" tracecad.py review "%CASE%" "%JSON%"
goto done
:retry
"%PY%" tracecad.py retry "%CASE%" "%JSON%"
:done
set "RC=%ERRORLEVEL%"
if exist "%CASE%\case.json" start "" "%CASE%"
pause
exit /b %RC%
:fail
echo Check your input and run again.
pause
exit /b 1
