@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (
  set "PY=py -3"
) else (
  set "PY=python"
)

if not exist ".venv\Scripts\python.exe" (
  echo [SmartSched] Creating virtual environment...
  %PY% -m venv .venv
  if errorlevel 1 goto :error
)

call ".venv\Scripts\activate.bat"
echo [SmartSched] Installing the project and dependencies...
python -m pip install --upgrade pip
python -m pip install -e .
if errorlevel 1 goto :error

echo [SmartSched] Starting Streamlit...
python -m streamlit run app.py
goto :eof

:error
echo.
echo SmartSched startup failed. Check Python 3.10+ is installed and network is available.
pause
exit /b 1
