@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher was not found. Install Python 3.11-3.14 and enable the Python launcher.
  if not "%VICE_INSTALL_ONLY%"=="1" pause
  exit /b 1
)

rem The supplied PySide6 desktop runtime does not require Tcl/Tk.
set "PYTHON_LAUNCHER="
if "%VICE_PYTHON_VERSION%"=="3.11" set "PYTHON_LAUNCHER=py -3.11"
if "%VICE_PYTHON_VERSION%"=="3.12" set "PYTHON_LAUNCHER=py -3.12"
if "%VICE_PYTHON_VERSION%"=="3.13" set "PYTHON_LAUNCHER=py -3.13"
if "%VICE_PYTHON_VERSION%"=="3.14" set "PYTHON_LAUNCHER=py -3.14"
if defined VICE_PYTHON_VERSION if not defined PYTHON_LAUNCHER (
  echo VICE_PYTHON_VERSION must be 3.11, 3.12, 3.13 or 3.14.
  if not "%VICE_INSTALL_ONLY%"=="1" pause
  exit /b 1
)

if defined VICE_PYTHON_VERSION (
  %PYTHON_LAUNCHER% -c "import sys; assert (3,11) <= sys.version_info[:2] < (3,15)" >nul 2>nul
  if errorlevel 1 (
    echo Python %VICE_PYTHON_VERSION% is installed but failed the supported-version check.
    echo This exact-version check will not silently switch interpreters.
    if not "%VICE_INSTALL_ONLY%"=="1" pause
    exit /b 1
  )
) else (
  for %%V in (3.14 3.13 3.12 3.11) do (
    if not defined PYTHON_LAUNCHER (
      py -%%V -c "import sys; assert (3,11) <= sys.version_info[:2] < (3,15)" >nul 2>nul
      if not errorlevel 1 set "PYTHON_LAUNCHER=py -%%V"
      if errorlevel 1 echo Python %%V unavailable or unsupported; trying the next version.
    )
  )
)

if not defined PYTHON_LAUNCHER (
  echo No installed Python 3.11-3.14 interpreter passed the VICE Python version check.
  echo Install a supported Python version and enable the Python launcher.
  if not "%VICE_INSTALL_ONLY%"=="1" pause
  exit /b 1
)
%PYTHON_LAUNCHER% -c "import sys; assert (3,11) <= sys.version_info[:2] < (3,15)"
if errorlevel 1 (
  echo The selected Python interpreter failed VICE's supported-version check.
  if not "%VICE_INSTALL_ONLY%"=="1" pause
  exit /b 1
)

rem Preserve a working legacy environment. New package folders reuse a shared,
rem dependency-versioned environment through a .venv directory junction.
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import sys; assert (3,11) <= sys.version_info[:2] < (3,15)" >nul 2>nul
  if errorlevel 1 (
    set "BACKUP_VENV=.venv-incompatible-%RANDOM%"
    call :preserve_incompatible_venv
    if errorlevel 1 (
      echo Existing .venv failed the supported Python version check and could not be preserved safely.
      echo A backup-name collision or rename error prevented changes.
      if not "%VICE_INSTALL_ONLY%"=="1" pause
      exit /b 1
    )
    echo Existing environment preserved under .venv-incompatible-*.
  )
)

%PYTHON_LAUNCHER% scripts\ensure_shared_environment.py --project-root "%CD%"
if errorlevel 1 (
  echo Could not prepare the VICE Python environment. See docs\TROUBLESHOOTING.md
  if not "%VICE_INSTALL_ONLY%"=="1" pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo VICE Python environment is missing its interpreter after setup.
  if not "%VICE_INSTALL_ONLY%"=="1" pause
  exit /b 1
)
if not exist "desktop-requirements.txt" (
  echo desktop-requirements.txt is missing. Cannot prepare the PySide6 desktop runtime.
  if not "%VICE_INSTALL_ONLY%"=="1" pause
  exit /b 1
)
echo Checking the pinned PySide6 desktop runtime (downloads only when required)...
".venv\Scripts\python.exe" scripts\ensure_desktop_environment.py --project-root "%CD%"
if errorlevel 1 (
  echo Could not prepare the PySide6 desktop runtime. See the error above.
  if not "%VICE_INSTALL_ONLY%"=="1" pause
  exit /b 1
)
".venv\Scripts\python.exe" -c "import PySide6; from vice.supplied_ui.main import main; from vice.supplied_ui.main_window import ViceMainWindow; from vice.supplied_ui.vice_backend import OllamaManager, WindowsActionBroker" >nul 2>nul
if errorlevel 1 (
  echo Supplied VICE workspace startup validation failed. VICE will not silently fall back to an older UI.
  if not "%VICE_INSTALL_ONLY%"=="1" pause
  exit /b 1
)
".venv\Scripts\python.exe" -c "import sys; assert (3,11) <= sys.version_info[:2] < (3,15)"
if errorlevel 1 (
  echo The VICE environment failed its supported Python version check.
  if not "%VICE_INSTALL_ONLY%"=="1" pause
  exit /b 1
)
if not exist "config.json" (
  if not exist "config.example.json" (
    echo config.example.json is missing. Cannot initialize VICE configuration.
    if not "%VICE_INSTALL_ONLY%"=="1" pause
    exit /b 1
  )
  copy /y "config.example.json" "config.json" >nul
  if errorlevel 1 (
    echo Could not create config.json from config.example.json.
    if not "%VICE_INSTALL_ONLY%"=="1" pause
    exit /b 1
  )
)
if "%VICE_INSTALL_ONLY%"=="1" (
  echo VICE dependencies and first-run configuration are ready.
  echo Supplied VICE workspace import check passed.
  echo Installer smoke-test mode requested; the app and model setup were not launched.
  endlocal
  exit /b 0
)
".venv\Scripts\python.exe" setup_model.py
if errorlevel 1 echo Model setup did not complete. You can retry it later with setup_model.bat.
".venv\Scripts\python.exe" launch_vice.py
if errorlevel 1 if not "%VICE_INSTALL_ONLY%"=="1" pause
endlocal
exit /b 0

:preserve_incompatible_venv
if exist "%BACKUP_VENV%" exit /b 1
ren ".venv" "%BACKUP_VENV%"
if errorlevel 1 exit /b 1
exit /b 0
