@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Run install_and_run.bat once before setting up voice.
  pause
  exit /b 1
)

".venv\Scripts\python.exe" -m pip install -r voice-requirements.txt
if errorlevel 1 goto fail

echo Installing optional Windows Core Audio and Sherpa-ONNX support...
".venv\Scripts\python.exe" -m pip install -r voice-optional-requirements.txt
if errorlevel 1 goto fail

set "VOICE_DIR=%LOCALAPPDATA%\ViceAI\voices"
if "%LOCALAPPDATA%"=="" set "VOICE_DIR=models\piper"
if not exist "%VOICE_DIR%" mkdir "%VOICE_DIR%"

echo.
echo VICE can install six optional offline neural voices (English US/UK and Hindi).
echo Each voice model uses additional disk space and requires an internet connection once.
set /p "INSTALL_PIPER=Install Piper and download the optional voice pack now? [Y/N]: "
if /I not "%INSTALL_PIPER%"=="Y" goto skip_piper

".venv\Scripts\python.exe" -m pip install -r piper-requirements.txt
if errorlevel 1 (
  echo Warning: Piper could not be installed. Continuing with Windows TTS.
  goto piper_done
)

set "PIPER_FAILED="
for %%V in (en_US-amy-medium en_US-ryan-medium en_GB-alba-medium en_GB-alan-medium hi_IN-pratham-medium hi_IN-priyamvada-medium) do (
  echo Installing voice %%V...
  ".venv\Scripts\python.exe" -m piper.download_voices %%V --download-dir "%VOICE_DIR%"
  if errorlevel 1 set "PIPER_FAILED=1"
)
if defined PIPER_FAILED echo Warning: One or more Piper voices failed to download. Installed voices remain usable.
if not defined PIPER_FAILED echo Piper voice pack installed in "%VOICE_DIR%".
goto piper_done

:skip_piper
echo Piper installation skipped. Windows TTS remains available as a fallback.

:piper_done
echo.
echo Preparing the offline Sherpa-ONNX CPU wake-word detector...
".venv\Scripts\python.exe" setup_wakeword_model.py
if errorlevel 1 goto fail

echo.
echo Preparing the local Silero speech-boundary detector...
".venv\Scripts\python.exe" setup_vad_model.py
if errorlevel 1 (
  echo Warning: Silero VAD setup failed. VICE will use adaptive RMS speech detection.
)

echo.
echo Offline Sherpa-ONNX wake-word detection is installed.
echo The wake phrase is VICE or HEY VICE. No general speech recognizer is kept running for wake-word detection.
echo Restart VICE, open Settings, and choose Voice to preview and select a voice.
echo Wake-word listening remains opt-in; enable it only when you want VICE to listen.
pause
exit /b 0

:fail
echo Voice setup did not complete. Check internet access, microphone permissions and Python compatibility.
pause
exit /b 1
