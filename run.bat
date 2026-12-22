@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.11 -m venv .venv
  if errorlevel 1 goto failed
)
set "PY=.venv\Scripts\python.exe"
if not exist ".venv\installed" (
  "%PY%" -m pip install -r requirements.txt
  if errorlevel 1 goto failed
  echo ready > .venv\installed
)
echo Open http://127.0.0.1:8000 when the server is ready.
"%PY%" -m uvicorn main:app --host 127.0.0.1 --port 8000
if errorlevel 1 goto failed
exit /b
:failed
echo Check the error above. Use 64-bit Python 3.11 with the Windows py launcher.
pause
exit /b 1
