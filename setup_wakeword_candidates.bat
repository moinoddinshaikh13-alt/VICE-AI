@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Run install_and_run.bat once before setting up wake-word candidates.
  pause
  exit /b 1
)

echo Installing optional wake-word candidate runtimes into VICE's existing Python environment...
".venv\Scripts\python.exe" -m pip install -r wakeword-candidate-runtime-requirements.txt
if errorlevel 1 goto fail

".venv\Scripts\python.exe" -c "import onnxruntime; from openwakeword.model import Model; from pymicro_wakeword import MicroWakeWord, MicroWakeWordFeatures; assert 'CPUExecutionProvider' in onnxruntime.get_available_providers()"
if errorlevel 1 goto fail

echo Candidate runtimes are available. Sherpa remains the default detector.
echo Configure a custom Hey VICE model and set wake_word_engine only after the model is installed.
pause
exit /b 0

:fail
echo Candidate runtime setup did not complete. Sherpa remains available and selected by default.
pause
exit /b 1
