# Troubleshooting

- **Repeated dependency downloads after extracting a new ZIP:** New VICE packages use a shared environment at %LOCALAPPDATA%\ViceAI\python-environments. The package's .venv folder is a junction to the matching shared environment. If Python and the dependency manifests are unchanged, VICE reuses it and pip skips packages that are already installed. If any dependency manifest changes, VICE creates a separate environment and keeps the older one so older VICE folders are not broken. Existing real per-folder .venv installations are preserved.

- **Python not found:** Install Python 3.11+ from python.org and enable the Python launcher/PATH.
- **Tkinter/Tcl DLL fails to load (including `_tkinter` ImportError or a blocked `libtommath.dll`):** VICE's desktop interface requires the native Tcl/Tk runtime. The normal `install_and_run.bat` launcher tests each installed supported interpreter in newest-first order (3.14, 3.13, 3.12, 3.11) and skips one whose Tkinter/Tcl DLLs cannot load. It then uses the first working interpreter. If an existing `.venv` fails the same check, the launcher preserves it as `.venv-incompatible-<number>` and creates a fresh environment; it does not delete the old environment or user data. If no interpreter passes, repair/reinstall Python with Tcl/Tk support or ask the device administrator to review the specific Windows App Control event. Do not disable Windows security controls just to run VICE.
- **Exact Python CI check:** Setting `VICE_PYTHON_VERSION=3.14` (or 3.11/3.12/3.13) makes the launcher test that exact version and fail clearly instead of silently switching. This keeps compatibility tests honest.
- **Ollama connection failed:** Start Ollama, then run `ollama list`. Keep the endpoint at `http://127.0.0.1:11434`.
- **Model not found:** Run `setup_model.bat`; it checks the model configured in `config.json` and asks before downloading it. You can also run `ollama pull <model-name>` manually.
- **Unsupported Python version:** VICE supports Python 3.11–3.14. The installer refuses unsupported versions and does not delete or replace a working existing `.venv`.
- **Dependency installation failed:** Read the first pip error in the terminal. Confirm that the selected interpreter can run `.venv\Scripts\python.exe -m pip --version`, then retry `install_and_run.bat`.
- **Slow responses:** Smaller quantized models may respond faster. Change the model only after benchmarking; do not expose Ollama to the LAN.
- **Application launch failed:** The alias may not be available on that Windows installation. Check the audit event and Windows installation.
- **File search slow:** Narrow `search_roots` in `config.json` to a smaller folder.
- **Android build issue:** Open the `android` folder in a recent Android Studio. Android Gradle Plugin versions may need updating to match the installed Android Studio/Gradle/JDK. The Android project is a starter, not yet a release-tested app.
