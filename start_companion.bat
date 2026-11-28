@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run install_and_run.bat once first to install dependencies.
  pause
  exit /b 1
)
echo VICE Companion uses HTTPS and a one-time pairing code.
echo Default is localhost-only; the Android phone cannot connect in this mode.
echo To connect an Android phone, both devices must be on a trusted private Wi-Fi network.
set "VICE_HOST=127.0.0.1"
choice /C YN /N /M "Allow connections from the private LAN for Android pairing? [Y/N] "
if errorlevel 2 goto localhost
if errorlevel 1 goto lan
:lan
set "VICE_HOST=0.0.0.0"
echo.
echo SECURITY WARNING: the service will listen on all interfaces.
echo Allow this program only on Private networks in Windows Firewall.
echo Never allow Public networks and never forward port 8765 from your router.
goto start
:localhost
echo.
echo VICE will listen only on this PC. LAN devices cannot connect.
:start
".venv\Scripts\python.exe" -m vice.pairing_server --host %VICE_HOST% --port 8765
pause
