@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher was not found. Install Python 3.11-3.14 and enable the Python launcher.
  pause
  exit /b 1
)

rem VICE needs a working Tcl/Tk runtime, not just a supported Python version.
rem An App Control policy can block a Tcl DLL such as libtommath.dll. In normal
rem installs, skip that interpreter and try the next supported version.
set "PYTHON_LAUNCHER="
if "%VICE_PYTHON_VERSION%"=="3.11" set "PYTHON_LAUNCHER=py -3.11"
if "%VICE_PYTHON_VERSION%"=="3.12" set "PYTHON_LAUNCHER=py -3.12"
if "%VICE_PYTHON_VERSION%"=="3.13" set "PYTHON_LAUNCHER=py -3.13"
if "%VICE_PYTHON_VERSION%"=="3.14" set "PYTHON_LAUNCHER=py -3.14"
if defined VICE_PYTHON_VERSION if not defined PYTHON_LAUNCHER (
  echo VICE_PYTHON_VERSION must be 3.11, 3.12, 3.13 or 3.14.
  pause
  exit /b 1
)

if defined VICE_PYTHON_VERSION (
  %PYTHON_LAUNCHER% -c "import sys, tkinter; assert (3,11) <= sys.version_info[:2] < (3,15); tkinter.Tcl().eval('info patchlevel')" >nul 2>nul
  if errorlevel 1 (
    echo Python %VICE_PYTHON_VERSION% is installed but its Tkinter/Tcl runtime could not be loaded.
    echo Check Windows App Control / security policy and the Python Tcl-Tk installation.
    echo This exact-version check will not silently switch interpreters.
    pause
    exit /b 1
  )
) else (
  for %%V in (3.14 3.13 3.12 3.11) do (
    if not defined PYTHON_LAUNCHER (
      py -%%V -c "import sys, tkinter; assert (3,11) <= sys.version_info[:2] < (3,15); tkinter.Tcl().eval('info patchlevel')" >nul 2>nul
      if not errorlevel 1 set "PYTHON_LAUNCHER=py -%%V"
      if errorlevel 1 echo Python %%V unavailable or its Tkinter/Tcl DLLs could not load; trying the next version.
    )
  )
)

if not defined PYTHON_LAUNCHER (
  echo No installed Python 3.11-3.14 interpreter passed the VICE Tkinter/Tcl startup check.
  echo Install or repair Python with Tcl/Tk support, or review Windows App Control policy.
  pause
  exit /b 1
)
%PYTHON_LAUNCHER% -c "import sys, tkinter; assert (3,11) <= sys.version_info[:2] < (3,15); tkinter.Tcl().eval('info patchlevel')"
if errorlevel 1 (
  echo The selected Python interpreter failed VICE's Tkinter/Tcl startup check.
  pause
  exit /b 1
)

rem Preserve a working legacy environment. New package folders reuse a shared,
rem dependency-versioned environment through a .venv directory junction.
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import sys, tkinter; assert (3,11) <= sys.version_info[:2] < (3,15); tkinter.Tcl().eval('info patchlevel')" >nul 2>nul
  if errorlevel 1 (
    set "BACKUP_VENV=.venv-incompatible-%RANDOM%"
    call :preserve_incompatible_venv
    if errorlevel 1 (
      echo Existing .venv failed the Tkinter check and could not be preserved safely.
      echo A backup-name collision or rename error prevented changes.
      pause
      exit /b 1
    )
    echo Existing environment preserved under .venv-incompatible-*.
  )
)

%PYTHON_LAUNCHER% scripts\ensure_shared_environment.py --project-root "%CD%"
if errorlevel 1 (
  echo Could not prepare the VICE Python environment. See docs\TROUBLESHOOTING.md
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo VICE Python environment is missing its interpreter after setup.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -c "import PySide6" >nul 2>nul
if errorlevel 1 (
  if not exist "desktop-requirements.txt" (
    echo PySide6 is not installed and desktop-requirements.txt is missing.
    pause
    exit /b 1
  )
  echo Installing the PySide6 desktop runtime and optional desktop dependencies...
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r desktop-requirements.txt
  if errorlevel 1 (
    echo Could not install the PySide6 desktop runtime. See the error above.
    pause
    exit /b 1
  )
)
".venv\Scripts\python.exe" -c "import PySide6; from vice.pyside6_app import run_pyside6" >nul 2>nul
if errorlevel 1 (
  echo PySide6 startup validation failed. VICE will not silently fall back to the legacy UI.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -c "import sys, tkinter; assert (3,11) <= sys.version_info[:2] < (3,15); tkinter.Tcl().eval('info patchlevel')"
if errorlevel 1 (
  echo The VICE environment cannot load Tkinter/Tcl.
  echo Check the Python installation and Windows App Control policy.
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
  echo VICE dependencies and first-run configuration are ready.
  echo Tkinter/Tcl startup check passed.
  echo Installer smoke-test mode requested; the app and model setup were not launched.
  endlocal
  exit /b 0
)
".venv\Scripts\python.exe" setup_model.py
if errorlevel 1 echo Model setup did not complete. You can retry it later with setup_model.bat.
".venv\Scripts\python.exe" main.py --pyside6
if errorlevel 1 pause
endlocal
exit /b 0

:preserve_incompatible_venv
if exist "%BACKUP_VENV%" exit /b 1
ren ".venv" "%BACKUP_VENV%"
if errorlevel 1 exit /b 1
exit /b 0
