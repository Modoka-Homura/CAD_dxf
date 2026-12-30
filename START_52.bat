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
set "SRC=%~f1"
if not defined SRC set /p "SRC=Scan image or photo folder: "
if not defined SRC goto fail
set "SRC=%SRC:"=%"
set "JOB=work\input52_%RANDOM%_%RANDOM%"
if exist "%SRC%\*" (
 "%PY%" tracecad.py prepare "%SRC%" "%JOB%" || goto fail
) else (
 "%PY%" tracecad.py scan "%SRC%" "%JOB%" --pick || goto fail
)
echo Send request.zip to the AI, then run RUN_52.bat
start "" "%JOB%"
pause
exit /b 0
:fail
echo Failed. Check console and audit.json.
pause
exit /b 1
