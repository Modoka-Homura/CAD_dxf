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
set "DEMO=work\demo_%RANDOM%_%RANDOM%"
"%PY%" tracecad.py demo "%DEMO%" || goto fail
start "" "%DEMO%\case\1\result"
pause
exit /b 0
:fail
echo Demo failed. Check Python 3.12 and dependency installation.
pause
exit /b 1
