@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo VICE virtual environment not found. Run install_and_run.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r dev-security-requirements.txt
if errorlevel 1 exit /b 1
uv lock --project "%CD%"
if errorlevel 1 (
  echo Lock generation failed. No lockfile was updated.
  exit /b 1
)
echo uv.lock generated. Review and commit it with matching Python/platform metadata.
endlocal
