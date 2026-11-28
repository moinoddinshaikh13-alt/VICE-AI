@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher was not found. Install Python 3.10–3.14 and try again.
  pause
  exit /b 1
)
py -3 -c "import sys; raise SystemExit(0 if (3,10) <= sys.version_info[:2] < (3,15) else 1)"
if errorlevel 1 (
  echo VICE requires Python 3.10 through 3.14. Install a supported version and try again.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  py -3 -m venv .venv
  if errorlevel 1 (
    echo Could not create virtual environment.
    pause
    exit /b 1
  )
)
".venv\Scripts\python.exe" -c "import sys; raise SystemExit(0 if (3,10) <= sys.version_info[:2] < (3,15) else 1)"
if errorlevel 1 (
  echo Existing .venv uses an unsupported Python version. Preserve it and recreate it manually with Python 3.10-3.14.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo Dependency installation failed. See docs\TROUBLESHOOTING.md
  pause
  exit /b 1
)
if not exist "config.json" (
  if not exist "config.example.json" (
    echo config.example.json is missing. Cannot initialize VICE configuration.
    pause
    exit /b 1
  )
  copy /y "config.example.json" "config.json" >nul
  if errorlevel 1 (
    echo Could not create config.json from config.example.json.
    pause
    exit /b 1
  )
)
if "%VICE_INSTALL_ONLY%"=="1" (
  echo VICE dependencies and first-run configuration are installed.
  echo Installer smoke-test mode requested; the app and model setup were not launched.
  endlocal
  exit /b 0
)
".venv\Scripts\python.exe" setup_model.py
if errorlevel 1 echo Model setup did not complete. You can retry it later with setup_model.bat.
".venv\Scripts\python.exe" main.py
if errorlevel 1 pause
endlocal
