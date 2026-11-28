    @echo off
    setlocal
    cd /d "%~dp0"
    if not exist ".venv\Scripts\python.exe" (
      echo VICE virtual environment not found. Run install_and_run.bat first.
      pause
      exit /b 1
    )
    ".venv\Scripts\python.exe" -m pip install -r desktop-requirements.txt
    if errorlevel 1 (
      echo Optional Windows desktop dependencies failed to install.
      pause
      exit /b 1
    )
    echo Optional Windows desktop controls are installed. Restart VICE.
    pause
    endlocal
