@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo VICE virtual environment not found. Run install_and_run.bat once first.
  pause
  exit /b 1
)

echo Installing pinned GFG browser, notification, loopback and PDF dependencies...
".venv\Scripts\python.exe" -m pip install --prefer-binary -r gfg-requirements.txt
if errorlevel 1 goto fail

echo Installing the isolated Chromium browser used by VICE...
".venv\Scripts\python.exe" -m playwright install chromium
if errorlevel 1 goto fail

echo Verifying GFG runtime dependencies...
".venv\Scripts\python.exe" -c "from importlib.util import find_spec; names=('playwright','winotify','soundcard','numpy','reportlab','uharfbuzz'); missing=[name for name in names if find_spec(name) is None]; print('Missing:', ', '.join(missing) if missing else 'none'); raise SystemExit(bool(missing))"
if errorlevel 1 goto fail

echo.
echo GFG browser, Windows notifications, optional loopback and PDF dependencies are ready.
echo Restart VICE and open GFG Classes to prepare the separate VICE sign-in profile.
echo Automatic attendance and lecture audio remain OFF until separately enabled in VICE.
echo For lecture notes, also install and download a local ASR model with setup_asr_models.bat.
echo WakeToRun requires Windows sleep/hibernate wake support; a fully shut-down PC cannot be powered on.
pause
endlocal
exit /b 0

:fail
echo GFG setup did not complete. No GFG automation settings were enabled.
echo Check the error above, internet access and available disk space, then retry setup_gfg.bat.
pause
endlocal
exit /b 1
